"""Diagnostics support for TermoAlert."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import TermoAlertConfigEntry
from .const import CONF_API_KEY

TO_REDACT = {CONF_API_KEY}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TermoAlertConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry (useful to tune parsing)."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "entry_data": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "system_raw": data.system.raw if data else None,
        "locations": {
            loc_id: {
                "config": loc.config,
                "avarii_raw": [a.raw for a in loc.avarii],
            }
            for loc_id, loc in (data.locations.items() if data else {})
        },
    }
