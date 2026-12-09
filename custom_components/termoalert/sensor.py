"""Sensor platform for TermoAlert."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TermoAlertConfigEntry
from .coordinator import LocationData, TermoAlertCoordinator
from .entity import TermoAlertLocationEntity, TermoAlertSystemEntity


@dataclass(frozen=True, kw_only=True)
class SystemSensorDescription(SensorEntityDescription):
    """Describes a system-wide sensor."""

    value_fn: Callable[[Any], Any]
    attr_fn: Callable[[Any], dict[str, Any]] | None = None


SYSTEM_SENSORS: tuple[SystemSensorDescription, ...] = (
    SystemSensorDescription(
        key="functionare_normala",
        translation_key="functionare_normala",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:heart-pulse",
        value_fn=lambda s: s.functionare_normala_pct,
    ),
    SystemSensorDescription(
        key="imobile_deficitare",
        translation_key="imobile_deficitare",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:home-alert",
        value_fn=lambda s: s.deficitare_pct,
        attr_fn=lambda s: {
            "count": s.deficitare_count,
            "total": s.total_count,
            **{f"breakdown_{k}": v for k, v in s.deficitare_breakdown.items()},
        },
    ),
    SystemSensorDescription(
        key="imobile_oprite",
        translation_key="imobile_oprite",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:home-off",
        value_fn=lambda s: s.oprite_pct,
        attr_fn=lambda s: {
            "count": s.oprite_count,
            "total": s.total_count,
            **{f"breakdown_{k}": v for k, v in s.oprite_breakdown.items()},
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TermoAlertConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TermoAlert sensors."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        TermoAlertSystemSensor(coordinator, desc) for desc in SYSTEM_SENSORS
    ]
    entities.append(TermoAlertFollowedSensor(coordinator))
    for loc_id in coordinator.data.locations:
        entities.append(TermoAlertLocationCountSensor(coordinator, loc_id))
        entities.append(TermoAlertLocationEtaSensor(coordinator, loc_id))
    async_add_entities(entities)


class TermoAlertSystemSensor(TermoAlertSystemEntity, SensorEntity):
    """City-wide gauge sensor."""

    entity_description: SystemSensorDescription

    def __init__(
        self, coordinator: TermoAlertCoordinator, description: SystemSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.system)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attr_fn:
            return self.entity_description.attr_fn(self.system)
        return None


class TermoAlertFollowedSensor(TermoAlertSystemEntity, SensorEntity):
    """How many followed (watched) outages are still active."""

    _attr_translation_key = "avarii_urmarite"
    _attr_icon = "mdi:bell-ring"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TermoAlertCoordinator) -> None:
        super().__init__(coordinator, "avarii_urmarite")

    @property
    def native_value(self) -> int:
        followed = self.coordinator.data.followed
        return sum(1 for v in followed.values() if v.get("active"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        followed = self.coordinator.data.followed
        return {
            "followed_ids": list(followed.keys()),
            "followed": [{"id": k, **v} for k, v in followed.items()],
        }


class TermoAlertLocationCountSensor(TermoAlertLocationEntity, SensorEntity):
    """Number of active outages affecting a location."""

    _attr_translation_key = "numar_avarii"
    _attr_icon = "mdi:alert-circle"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TermoAlertCoordinator, location_id: str) -> None:
        super().__init__(coordinator, location_id, "numar_avarii")

    @property
    def native_value(self) -> int:
        loc = self.location
        return len(loc.active_avarii) if loc else 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        loc = self.location
        if not loc:
            return None
        return {
            "pt_name": loc.config.get("pt_name"),
            "street": loc.config.get("street"),
            "avarii": [a.as_dict() for a in loc.active_avarii],
        }


class TermoAlertLocationEtaSensor(TermoAlertLocationEntity, SensorEntity):
    """Earliest estimated repair time for a location."""

    _attr_translation_key = "next_remediere"
    _attr_icon = "mdi:clock-alert"

    def __init__(self, coordinator: TermoAlertCoordinator, location_id: str) -> None:
        super().__init__(coordinator, location_id, "next_remediere")

    @property
    def native_value(self) -> str | None:
        loc = self.location
        if not loc:
            return None
        return loc.next_eta or "N/A"
