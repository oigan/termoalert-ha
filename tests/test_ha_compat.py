"""Regressions against the real Home Assistant runtime, without network I/O."""

import homeassistant  # Initialize HA's validation compatibility layer first.
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import make_mocked_request
from homeassistant.components.http.const import KEY_HASS


@pytest.mark.parametrize("platform", ["sensor", "binary_sensor"])
def test_platform_imports_on_current_home_assistant(platform):
    module = importlib.import_module(f"custom_components.termoalert.{platform}")
    assert callable(module.async_setup_entry)


def test_manifest_declares_required_http_dependency():
    path = Path(__file__).parents[1] / "custom_components/termoalert/manifest.json"
    assert "http" in json.loads(path.read_text()).get("dependencies", [])


@pytest.mark.asyncio
async def test_map_endpoint_uses_native_home_assistant_application_key():
    from custom_components.termoalert import TermoAlertPointsView
    from custom_components.termoalert.api import MapPoint

    point = MapPoint.from_json(
        {"denumire": "Fixture PT", "latitudine": 44.4, "longitudine": 26.1}
    )
    data = SimpleNamespace(
        locations={"fixture": SimpleNamespace(config={"pt_name": "Fixture PT"})},
        points=[point],
    )
    entry = SimpleNamespace(runtime_data=SimpleNamespace(data=data))
    hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda _: [entry]))
    app = web.Application()
    app[KEY_HASS] = hass
    request = make_mocked_request("GET", "/api/termoalert/points", app=app)

    response = await TermoAlertPointsView().get(request)

    assert response.status == 200
    payload = json.loads(response.body)
    assert len(payload["points"]) == 1
    assert payload["points"][0]["name"] == "Fixture PT"
    assert payload["points"][0]["mine"] is True
    assert TermoAlertPointsView.requires_auth is True
