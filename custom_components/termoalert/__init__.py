"""The TermoAlert (CMTEB) integration."""

from __future__ import annotations

import logging

import voluptuous as vol
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.const import KEY_HASS
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
import homeassistant.helpers.config_validation as cv

from .const import DOMAIN, SERVICE_FOLLOW, SERVICE_UNFOLLOW
from .coordinator import TermoAlertCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]

type TermoAlertConfigEntry = ConfigEntry[TermoAlertCoordinator]


class TermoAlertPointsView(HomeAssistantView):
    """Serve heating-point map data to the Lovelace map card."""

    url = "/api/termoalert/points"
    name = "api:termoalert:points"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app[KEY_HASS]
        points: list[dict] = []
        for entry in hass.config_entries.async_entries(DOMAIN):
            coord: TermoAlertCoordinator | None = getattr(entry, "runtime_data", None)
            if coord and coord.data:
                mine = {
                    _norm(loc.config.get("pt_name"))
                    for loc in coord.data.locations.values()
                    if loc.config.get("pt_name")
                }
                for p in coord.data.points:
                    d = p.as_dict()
                    d["mine"] = _norm(d.get("name")) in mine if mine else False
                    points.append(d)
                break
        return self.json({"points": points})


def _norm(s) -> str:
    return str(s or "").strip().lower()


def _get_coordinator(hass: HomeAssistant) -> TermoAlertCoordinator | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        coord = getattr(entry, "runtime_data", None)
        if coord:
            return coord
    return None


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_FOLLOW):
        return

    async def _follow(call: ServiceCall) -> None:
        coord = _get_coordinator(hass)
        if coord:
            await coord.async_follow(
                call.data["avarie_id"],
                call.data.get("title"),
                call.data.get("location"),
            )

    async def _unfollow(call: ServiceCall) -> None:
        coord = _get_coordinator(hass)
        if coord:
            await coord.async_unfollow(call.data["avarie_id"])

    hass.services.async_register(
        DOMAIN,
        SERVICE_FOLLOW,
        _follow,
        schema=vol.Schema(
            {
                vol.Required("avarie_id"): cv.string,
                vol.Optional("title"): cv.string,
                vol.Optional("location"): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UNFOLLOW,
        _unfollow,
        schema=vol.Schema({vol.Required("avarie_id"): cv.string}),
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: TermoAlertConfigEntry
) -> bool:
    """Set up TermoAlert from a config entry."""
    coordinator = TermoAlertCoordinator(hass, entry)
    await coordinator.async_load_followed()
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    if not hass.data.get(f"{DOMAIN}_view"):
        hass.http.register_view(TermoAlertPointsView())
        hass.data[f"{DOMAIN}_view"] = True
    _register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: TermoAlertConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(
    hass: HomeAssistant, entry: TermoAlertConfigEntry
) -> None:
    """Reload the entry when options (locations, interval) change."""
    await hass.config_entries.async_reload(entry.entry_id)
