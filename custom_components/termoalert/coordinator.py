"""DataUpdateCoordinator for TermoAlert."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    Avarie,
    MapPoint,
    SystemStatus,
    TermoAlertApi,
    TermoAlertAuthError,
    TermoAlertConnectionError,
)
from .const import (
    CONF_API_KEY,
    CONF_API_KEY_HEADER,
    CONF_BASE_URL,
    CONF_LOC_ID,
    CONF_LOC_NAME,
    CONF_LOC_PT_ID,
    CONF_LOC_PT_NAME,
    CONF_LOC_SECTOR,
    CONF_LOCATIONS,
    CONF_SCAN_INTERVAL,
    DEFAULT_API_KEY_HEADER,
    DEFAULT_BASE_URL,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    EVENT_AVARIE_CLEARED,
    EVENT_FOLLOWED_RESOLVED,
    EVENT_NEW_AVARIE,
    STORAGE_KEY,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class LocationData:
    """Per-location computed state."""

    config: dict[str, Any]
    avarii: list[Avarie] = field(default_factory=list)

    @property
    def id(self) -> str:
        return str(self.config.get(CONF_LOC_ID))

    @property
    def name(self) -> str:
        return str(self.config.get(CONF_LOC_NAME, "Locatie"))

    @property
    def active_avarii(self) -> list[Avarie]:
        return [a for a in self.avarii if not a.resolved]

    @property
    def heating_down(self) -> bool:
        return any(a.affects_heating for a in self.active_avarii)

    @property
    def hotwater_down(self) -> bool:
        return any(a.affects_hotwater for a in self.active_avarii)

    @property
    def next_eta(self) -> str | None:
        etas = [a.eta for a in self.active_avarii if a.eta and "n/a" not in a.eta.lower()]
        return sorted(etas)[0] if etas else None


@dataclass
class TermoAlertData:
    """Top-level coordinator payload."""

    system: SystemStatus
    locations: dict[str, LocationData]
    points: list[MapPoint] = field(default_factory=list)
    followed: dict[str, dict[str, Any]] = field(default_factory=dict)

    def all_active_avarii(self) -> dict[str, Avarie]:
        out: dict[str, Avarie] = {}
        for loc in self.locations.values():
            for a in loc.active_avarii:
                if a.avarie_id:
                    out[a.avarie_id] = a
        return out


class TermoAlertCoordinator(DataUpdateCoordinator[TermoAlertData]):
    """Fetches system status and per-location outages."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        data = entry.data
        options = entry.options
        minutes = options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=int(minutes)),
        )
        self.api = TermoAlertApi(
            async_get_clientsession(hass),
            data.get(CONF_BASE_URL, DEFAULT_BASE_URL),
            data[CONF_API_KEY],
            data.get(CONF_API_KEY_HEADER, DEFAULT_API_KEY_HEADER),
        )
        # Remember which avarie ids were active last cycle, per location.
        self._seen: dict[str, set[str]] = {}
        # Followed (watched) outages, persisted across restarts.
        self._store: Store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.followed: dict[str, dict[str, Any]] = {}

    async def async_load_followed(self) -> None:
        data = await self._store.async_load()
        if isinstance(data, dict):
            self.followed = {str(k): v for k, v in data.items() if isinstance(v, dict)}

    async def async_follow(
        self, avarie_id: str, title: str | None, location: str | None
    ) -> None:
        self.followed[str(avarie_id)] = {
            "title": title,
            "location": location,
            "active": True,
        }
        await self._store.async_save(self.followed)
        await self.async_request_refresh()

    async def async_unfollow(self, avarie_id: str) -> None:
        if self.followed.pop(str(avarie_id), None) is not None:
            await self._store.async_save(self.followed)
            await self.async_request_refresh()

    @property
    def locations_config(self) -> list[dict[str, Any]]:
        return list(self.entry.options.get(CONF_LOCATIONS, []))

    async def _async_update_data(self) -> TermoAlertData:
        try:
            system = await self.api.get_system_status()
        except TermoAlertAuthError as err:
            raise UpdateFailed(f"Authentication failed: {err}") from err
        except TermoAlertConnectionError as err:
            raise UpdateFailed(f"Connection failed: {err}") from err

        locations: dict[str, LocationData] = {}
        for cfg in self.locations_config:
            loc = LocationData(config=cfg)
            pt_id = cfg.get(CONF_LOC_PT_ID)
            sector = cfg.get(CONF_LOC_SECTOR)
            try:
                if pt_id:
                    loc.avarii = await self.api.get_avarii_for_pt(str(pt_id))
                elif sector:
                    all_sector = await self.api.get_avarii_for_sector(sector)
                    loc.avarii = self._filter_by_pt_name(
                        all_sector, cfg.get(CONF_LOC_PT_NAME)
                    )
            except TermoAlertConnectionError as err:
                _LOGGER.warning(
                    "Could not refresh location %s: %s", loc.name, err
                )
                # Keep previous data if we have it, otherwise empty.
                if self.data and loc.id in self.data.locations:
                    loc.avarii = self.data.locations[loc.id].avarii
            locations[loc.id] = loc
            self._fire_events(loc)

        points: list[MapPoint] = []
        try:
            points = await self.api.get_map_points()
        except TermoAlertConnectionError as err:
            _LOGGER.debug("Could not refresh map points: %s", err)
            if self.data:
                points = self.data.points

        data = TermoAlertData(
            system=system, locations=locations, points=points
        )
        await self._process_followed(data)
        return data

    async def _process_followed(self, data: TermoAlertData) -> None:
        """Mark followed outages active/resolved; emit + prune resolved ones."""
        if not self.followed:
            return
        active = data.all_active_avarii()
        resolved_ids: list[str] = []
        for fid, info in list(self.followed.items()):
            still = fid in active
            info["active"] = still
            if not still:
                # It was active when followed and is now gone → resolved.
                self.hass.bus.async_fire(
                    EVENT_FOLLOWED_RESOLVED,
                    {"id": fid, **{k: info.get(k) for k in ("title", "location")}},
                )
                resolved_ids.append(fid)
        for fid in resolved_ids:
            self.followed.pop(fid, None)
        if resolved_ids:
            await self._store.async_save(self.followed)
        data.followed = dict(self.followed)

    @staticmethod
    def _filter_by_pt_name(
        avarii: list[Avarie], pt_name: str | None
    ) -> list[Avarie]:
        if not pt_name:
            return avarii
        needle = pt_name.lower()
        matched: list[Avarie] = []
        for a in avarii:
            blob = str(a.affected_points).lower() + str(a.raw).lower()
            if needle in blob:
                matched.append(a)
        return matched or avarii

    def _fire_events(self, loc: LocationData) -> None:
        current = {a.avarie_id for a in loc.active_avarii if a.avarie_id}
        previous = self._seen.get(loc.id, set())
        # Only emit transitions once we have an established baseline.
        if loc.id in self._seen:
            for a in loc.active_avarii:
                if a.avarie_id and a.avarie_id not in previous:
                    self.hass.bus.async_fire(
                        EVENT_NEW_AVARIE,
                        {"location": loc.name, "location_id": loc.id, **a.as_dict()},
                    )
            for cleared in previous - current:
                self.hass.bus.async_fire(
                    EVENT_AVARIE_CLEARED,
                    {"location": loc.name, "location_id": loc.id, "id": cleared},
                )
        self._seen[loc.id] = current
