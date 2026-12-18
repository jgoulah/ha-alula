"""Runtime fixes for older pyalula releases.

pyalula 0.1.1 (the version on PyPI) crashes when the API returns a null
armingLevel or a null zone deviceType. Newer pyalula handles both. When an
older pyalula is installed, patch those two parsers so the integration can
still set up. An unknown arm state is reported as None.
"""

from __future__ import annotations

from pyalula import client as _client
from pyalula.models import ArmState

HAS_UNKNOWN_STATE = hasattr(ArmState, "UNKNOWN")


def apply() -> None:
    """Patch pyalula parsers if the installed version lacks null handling."""
    if HAS_UNKNOWN_STATE or getattr(ArmState, "_alula_patched", False):
        return

    orig_from_api = ArmState.from_api.__func__

    def from_api(cls, value):  # type: ignore[no-untyped-def]
        if not value:
            return None
        return orig_from_api(cls, value)

    ArmState.from_api = classmethod(from_api)
    ArmState._alula_patched = True

    orig_parse_device_type = _client._parse_device_type

    def parse_device_type(device_type):  # type: ignore[no-untyped-def]
        return orig_parse_device_type(device_type or "")

    _client._parse_device_type = parse_device_type
