"""Shared entity bases for TermoAlert."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL_LOCATION, MODEL_SYSTEM
from .coordinator import LocationData, TermoAlertCoordinator


class TermoAlertSystemEntity(CoordinatorEntity[TermoAlertCoordinator]):
    """Base for the city-wide system entities (one device)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TermoAlertCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_system_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.entry.entry_id}_system")},
            name="TermoAlert — București",
            manufacturer=MANUFACTURER,
            model=MODEL_SYSTEM,
            configuration_url="https://cmteb.ro",
        )

    @property
    def system(self):
        return self.coordinator.data.system


class TermoAlertLocationEntity(CoordinatorEntity[TermoAlertCoordinator]):
    """Base for per-location entities (one device per location)."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TermoAlertCoordinator, location_id: str, key: str
    ) -> None:
        super().__init__(coordinator)
        self._location_id = location_id
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{location_id}_{key}"
        name = self.location.name if self.location else location_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.entry.entry_id}_{location_id}")},
            name=f"TermoAlert — {name}",
            manufacturer=MANUFACTURER,
            model=MODEL_LOCATION,
            via_device=(DOMAIN, f"{coordinator.entry.entry_id}_system"),
        )

    @property
    def location(self) -> LocationData | None:
        return self.coordinator.data.locations.get(self._location_id)

    @property
    def available(self) -> bool:
        return super().available and self.location is not None
