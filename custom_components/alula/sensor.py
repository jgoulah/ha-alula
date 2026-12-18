"""Virtual keypad display sensor for the Alula integration."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_COORDINATOR, DOMAIN
from .coordinator import AlulaCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the keypad display sensor."""
    coordinator: AlulaCoordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    async_add_entities([AlulaKeypadSensor(coordinator)])


class AlulaKeypadSensor(CoordinatorEntity[AlulaCoordinator], SensorEntity):
    """Text currently shown on the panel's virtual keypad."""

    _attr_has_entity_name = True
    _attr_name = "Keypad"
    _attr_icon = "mdi:dialpad"

    @property
    def unique_id(self) -> str:
        return f"alula_{self.coordinator.data.id}_keypad"

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.data.id)},
            name=self.coordinator.data.name,
            manufacturer="Alula",
        )

    @property
    def native_value(self) -> str | None:
        return self.coordinator.keypad.text

    @property
    def extra_state_attributes(self) -> dict:
        keypad = self.coordinator.keypad
        return {"line1": keypad.line1, "line2": keypad.line2, "lights": keypad.lights}
