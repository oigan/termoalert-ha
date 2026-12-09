"""Binary sensor platform for TermoAlert."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TermoAlertConfigEntry
from .coordinator import TermoAlertCoordinator
from .entity import TermoAlertLocationEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TermoAlertConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TermoAlert binary sensors (one problem sensor per location)."""
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []
    for loc_id in coordinator.data.locations:
        entities.append(TermoAlertAvarieBinarySensor(coordinator, loc_id))
        entities.append(
            TermoAlertUtilityBinarySensor(coordinator, loc_id, "incalzire")
        )
        entities.append(
            TermoAlertUtilityBinarySensor(coordinator, loc_id, "apa_calda")
        )
    async_add_entities(entities)


class TermoAlertAvarieBinarySensor(TermoAlertLocationEntity, BinarySensorEntity):
    """On when the location has any active outage."""

    _attr_translation_key = "avarie"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: TermoAlertCoordinator, location_id: str) -> None:
        super().__init__(coordinator, location_id, "avarie")

    @property
    def is_on(self) -> bool:
        loc = self.location
        return bool(loc and loc.active_avarii)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        loc = self.location
        if not loc:
            return None
        return {
            "count": len(loc.active_avarii),
            "pt_name": loc.config.get("pt_name"),
            "street": loc.config.get("street"),
            "avarii": [a.as_dict() for a in loc.active_avarii],
        }


class TermoAlertUtilityBinarySensor(TermoAlertLocationEntity, BinarySensorEntity):
    """On when a specific utility (heating / hot water) is affected."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self, coordinator: TermoAlertCoordinator, location_id: str, utility: str
    ) -> None:
        super().__init__(coordinator, location_id, f"status_{utility}")
        self._utility = utility
        self._attr_translation_key = f"status_{utility}"
        self._attr_icon = (
            "mdi:radiator" if utility == "incalzire" else "mdi:water-thermometer"
        )

    @property
    def is_on(self) -> bool:
        loc = self.location
        if not loc:
            return False
        return loc.heating_down if self._utility == "incalzire" else loc.hotwater_down
