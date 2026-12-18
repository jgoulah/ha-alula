"""Virtual keypad support for panels that don't speak the Helix protocol.

Some panels (typically a legacy panel behind an Alula communicator) reject
every device.helix request with "Invalid device type" and report a null
armingLevel over REST. The device.keypad channel still works for them: it
pushes the two text lines a wall keypad would show, e.g.

    {"channel": "device.keypad",
     "event": {"data": {"line1": "System Armed", "line2": "in Away Mode",
                        "lights": []}}}

KeypadMonitor watches the client's incoming WebSocket messages, keeps the
latest display text, derives an arm state from it, and notes when the panel
has rejected the helix channel.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import Any

from homeassistant.components.alarm_control_panel import AlarmControlPanelState

_LOGGER = logging.getLogger(__name__)

_TRIGGERED = re.compile(r"\b(alarm|burglary|fire)\b")


def parse_arm_state(text: str) -> AlarmControlPanelState | None:
    """Map keypad display text to an arm state, or None if unrecognized.

    Unrecognized text (zone faults, trouble messages, ...) returns None so
    the caller keeps the last known state.
    """
    t = " ".join(text.lower().split())
    if _TRIGGERED.search(t) and "cancel" not in t and "memory" not in t:
        return AlarmControlPanelState.TRIGGERED
    if "entry delay" in t:
        return AlarmControlPanelState.PENDING
    if "exit delay" in t:
        return AlarmControlPanelState.ARMING
    if "disarm" in t or "ready to arm" in t or "not ready" in t:
        return AlarmControlPanelState.DISARMED
    if "armed" in t:
        if "away" in t:
            return AlarmControlPanelState.ARMED_AWAY
        if "stay" in t or "home" in t:
            return AlarmControlPanelState.ARMED_HOME
        if "night" in t:
            return AlarmControlPanelState.ARMED_NIGHT
    return None


class KeypadMonitor:
    """Tracks keypad display and helix support from WebSocket messages."""

    def __init__(self, on_change: Callable[[], None]) -> None:
        self._on_change = on_change
        self.line1: str | None = None
        self.line2: str | None = None
        self.lights: list = []
        self.arm_state: AlarmControlPanelState | None = None
        self.helix_unsupported = False
        self._unrecognized: set[str] = set()

    @property
    def text(self) -> str | None:
        if self.line1 is None and self.line2 is None:
            return None
        return " ".join(p for p in (self.line1, self.line2) if p)

    def attach(self, client: Any) -> None:
        """Wrap the client's WebSocket message handler to see every message."""
        orig = client._handle_ws_message

        async def handle(msg: dict) -> None:
            try:
                self.ingest(msg)
            except Exception:  # never break the client's receive loop
                _LOGGER.exception("Error parsing Alula keypad message")
            await orig(msg)

        client._handle_ws_message = handle

    def ingest(self, msg: dict) -> None:
        channel = msg.get("channel")

        error = msg.get("error")
        if channel == "device.helix" and isinstance(error, dict):
            if "invalid device type" in str(error.get("detail", "")).lower():
                if not self.helix_unsupported:
                    _LOGGER.info(
                        "Panel does not support the helix channel; using the "
                        "virtual keypad for arm state, zones unavailable"
                    )
                self.helix_unsupported = True
            return

        if channel != "device.keypad":
            return
        data = (msg.get("event") or {}).get("data")
        if not isinstance(data, dict):
            return

        self.line1 = (data.get("line1") or "").strip()
        self.line2 = (data.get("line2") or "").strip()
        self.lights = data.get("lights") or []

        state = parse_arm_state(self.text or "")
        if state is not None:
            self.arm_state = state
        elif self.text and self.text not in self._unrecognized:
            self._unrecognized.add(self.text)
            _LOGGER.info(
                "Unrecognized Alula keypad text %r; keeping state %s",
                self.text,
                self.arm_state,
            )
        _LOGGER.debug("Keypad: %r -> %s", self.text, self.arm_state)
        self._on_change()
