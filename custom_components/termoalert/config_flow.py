"""Config and options flow for TermoAlert."""

from __future__ import annotations

import logging
import uuid
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .api import (
    PtCandidate,
    Street,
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
    CONF_LOC_STREET,
    CONF_LOCATIONS,
    CONF_SCAN_INTERVAL,
    DEFAULT_API_KEY,
    DEFAULT_API_KEY_HEADER,
    DEFAULT_BASE_URL,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    MIN_SCAN_INTERVAL_MINUTES,
)

_LOGGER = logging.getLogger(__name__)


def _build_api(hass, data: dict[str, Any]) -> TermoAlertApi:
    return TermoAlertApi(
        async_get_clientsession(hass),
        data.get(CONF_BASE_URL, DEFAULT_BASE_URL),
        data[CONF_API_KEY],
        data.get(CONF_API_KEY_HEADER, DEFAULT_API_KEY_HEADER),
    )


def _street_options(streets: list[Street]) -> list[SelectOptionDict]:
    out: list[SelectOptionDict] = []
    for s in streets:
        if s.street_id is None:
            continue
        out.append(SelectOptionDict(value=str(s.street_id), label=s.label or str(s.street_id)))
    return out


def _pt_options(cands: list[PtCandidate]) -> list[SelectOptionDict]:
    seen: dict[str, SelectOptionDict] = {}
    for c in cands:
        if not c.pt_id or c.pt_id in seen:
            continue
        label = f"{c.pt_name or '?'}"
        if c.sector:
            label += f" (S{c.sector})"
        if c.streets_label:
            label += f" — {c.streets_label[:70]}"
        value = "|".join([str(c.pt_id), str(c.pt_name or ""), str(c.sector or "")])
        seen[c.pt_id] = SelectOptionDict(value=value, label=label)
    return list(seen.values())


class _LocationMixin:
    """Shared street→PT resolution for config and options flows."""

    hass: Any
    _streets: list[Street]
    _pts: list[PtCandidate]
    _pending: dict[str, Any]

    def _api_data(self) -> dict[str, Any]:
        raise NotImplementedError

    async def _do_street_search(
        self, user_input: dict[str, Any], next_step: str
    ) -> tuple[ConfigFlowResult | None, dict[str, str]]:
        errors: dict[str, str] = {}
        self._pending = {
            CONF_LOC_NAME: user_input.get(CONF_LOC_NAME, "Acasa").strip(),
            CONF_LOC_STREET: user_input[CONF_LOC_STREET].strip(),
        }
        api = _build_api(self.hass, self._api_data())
        try:
            self._streets = await api.search_streets(self._pending[CONF_LOC_STREET])
        except TermoAlertConnectionError:
            return None, {"base": "cannot_connect"}
        if not self._streets:
            return None, {"base": "no_street"}
        return (await getattr(self, next_step)()), errors

    async def _resolve_pts(self, street_id: str) -> list[str]:
        api = _build_api(self.hass, self._api_data())
        try:
            self._pts = await api.get_points_for_street(street_id)
        except TermoAlertConnectionError:
            self._pts = []
        return []

    def _make_location(self, user_input: dict[str, Any]) -> dict[str, Any]:
        raw = user_input.get(CONF_LOC_PT_ID, "")
        parts = raw.split("|")
        sector = user_input.get(CONF_LOC_SECTOR)
        return {
            CONF_LOC_ID: uuid.uuid4().hex[:8],
            CONF_LOC_NAME: self._pending.get(CONF_LOC_NAME, "Acasa"),
            CONF_LOC_STREET: self._pending.get(CONF_LOC_STREET),
            CONF_LOC_PT_ID: parts[0] or None,
            CONF_LOC_PT_NAME: parts[1] if len(parts) > 1 and parts[1] else None,
            CONF_LOC_SECTOR: (
                int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else sector
            ),
        }


class TermoAlertConfigFlow(ConfigFlow, _LocationMixin, domain=DOMAIN):
    """Initial setup."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._streets: list[Street] = []
        self._pts: list[PtCandidate] = []
        self._pending: dict[str, Any] = {}

    def _api_data(self) -> dict[str, Any]:
        return self._data

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._data = {
                CONF_BASE_URL: user_input.get(CONF_BASE_URL, DEFAULT_BASE_URL),
                CONF_API_KEY: user_input[CONF_API_KEY].strip(),
                CONF_API_KEY_HEADER: user_input.get(
                    CONF_API_KEY_HEADER, DEFAULT_API_KEY_HEADER
                ),
            }
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            api = _build_api(self.hass, self._data)
            try:
                await api.get_system_status()
            except TermoAlertAuthError:
                errors["base"] = "invalid_auth"
            except TermoAlertConnectionError:
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_location()

        schema = vol.Schema(
            {
                vol.Required(CONF_API_KEY, default=DEFAULT_API_KEY): TextSelector(),
                vol.Optional(CONF_BASE_URL, default=DEFAULT_BASE_URL): TextSelector(),
                vol.Optional(
                    CONF_API_KEY_HEADER, default=DEFAULT_API_KEY_HEADER
                ): TextSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            result, errors = await self._do_street_search(
                user_input, "async_step_pick_street"
            )
            if result is not None:
                return result
        schema = vol.Schema(
            {
                vol.Required(CONF_LOC_NAME, default="Acasa"): TextSelector(),
                vol.Required(CONF_LOC_STREET): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="location", data_schema=schema, errors=errors
        )

    async def async_step_pick_street(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if len(self._streets) == 1 and user_input is None:
            await self._resolve_pts(str(self._streets[0].street_id))
            return await self.async_step_pick_pt()
        if user_input is not None:
            await self._resolve_pts(user_input[CONF_LOC_STREET])
            return await self.async_step_pick_pt()
        schema = vol.Schema(
            {
                vol.Required(CONF_LOC_STREET): SelectSelector(
                    SelectSelectorConfig(
                        options=_street_options(self._streets),
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="pick_street", data_schema=schema)

    async def async_step_pick_pt(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not self._pts:
            return self.async_abort(reason="no_points")
        if user_input is not None:
            location = self._make_location(user_input)
            return self.async_create_entry(
                title="TermoAlert",
                data={
                    CONF_BASE_URL: self._data[CONF_BASE_URL],
                    CONF_API_KEY: self._data[CONF_API_KEY],
                    CONF_API_KEY_HEADER: self._data[CONF_API_KEY_HEADER],
                },
                options={
                    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL_MINUTES,
                    CONF_LOCATIONS: [location],
                },
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_LOC_PT_ID): SelectSelector(
                    SelectSelectorConfig(
                        options=_pt_options(self._pts),
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="pick_pt",
            data_schema=schema,
            description_placeholders={"street": self._pending.get(CONF_LOC_STREET, "")},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TermoAlertOptionsFlow()


class TermoAlertOptionsFlow(OptionsFlow, _LocationMixin):
    """Add/remove locations and tune polling."""

    def __init__(self) -> None:
        self._streets: list[Street] = []
        self._pts: list[PtCandidate] = []
        self._pending: dict[str, Any] = {}

    def _api_data(self) -> dict[str, Any]:
        return self.config_entry.data

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["settings", "add_location", "remove_location"],
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self._save({CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])})
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_MINUTES,
                        max=360,
                        step=5,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="min",
                    )
                )
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)

    async def async_step_add_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            result, errors = await self._do_street_search(
                user_input, "async_step_pick_street"
            )
            if result is not None:
                return result
        schema = vol.Schema(
            {
                vol.Required(CONF_LOC_NAME, default="Locatie"): TextSelector(),
                vol.Required(CONF_LOC_STREET): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="add_location", data_schema=schema, errors=errors
        )

    async def async_step_pick_street(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if len(self._streets) == 1 and user_input is None:
            await self._resolve_pts(str(self._streets[0].street_id))
            return await self.async_step_pick_pt()
        if user_input is not None:
            await self._resolve_pts(user_input[CONF_LOC_STREET])
            return await self.async_step_pick_pt()
        schema = vol.Schema(
            {
                vol.Required(CONF_LOC_STREET): SelectSelector(
                    SelectSelectorConfig(
                        options=_street_options(self._streets),
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="pick_street", data_schema=schema)

    async def async_step_pick_pt(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not self._pts:
            return self.async_abort(reason="no_points")
        if user_input is not None:
            location = self._make_location(user_input)
            locations = list(self.config_entry.options.get(CONF_LOCATIONS, []))
            locations.append(location)
            return self._save({CONF_LOCATIONS: locations})
        schema = vol.Schema(
            {
                vol.Required(CONF_LOC_PT_ID): SelectSelector(
                    SelectSelectorConfig(
                        options=_pt_options(self._pts),
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="pick_pt",
            data_schema=schema,
            description_placeholders={"street": self._pending.get(CONF_LOC_STREET, "")},
        )

    async def async_step_remove_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        locations = list(self.config_entry.options.get(CONF_LOCATIONS, []))
        if user_input is not None:
            remove = user_input.get("remove", [])
            keep = [l for l in locations if l.get(CONF_LOC_ID) not in remove]
            return self._save({CONF_LOCATIONS: keep})
        options = [
            SelectOptionDict(
                value=str(loc.get(CONF_LOC_ID)),
                label=f"{loc.get(CONF_LOC_NAME)} — {loc.get(CONF_LOC_PT_NAME) or loc.get(CONF_LOC_PT_ID)}",
            )
            for loc in locations
        ]
        schema = vol.Schema(
            {
                vol.Required("remove", default=[]): SelectSelector(
                    SelectSelectorConfig(
                        options=options, multiple=True, mode=SelectSelectorMode.LIST
                    )
                )
            }
        )
        return self.async_show_form(step_id="remove_location", data_schema=schema)

    def _save(self, changes: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(
            title="", data={**self.config_entry.options, **changes}
        )
