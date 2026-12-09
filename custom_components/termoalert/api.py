"""Async HTTP client and response models for the TermoAlert (CMTEB) API.

Talks to the CMTEB TermoAlert service at ``https://avarii-api.cmteb.ro/api/``.
Every request carries the service API key in the ``apikey`` header.

Endpoints
---------
``GET indicatori/live`` → object::

    {"totalImobile":9215,
     "numarImobileDeficitare":3481,"numarImobileDeficitareACC":0,
     "numarImobileDeficitareINC":3351,"numarImobileDeficitareACCINC":130,
     "numarImobileOprite":2,"numarImobileOpriteACC":0,
     "numarImobileOpriteINC":0,"numarImobileOpriteACCINC":2,
     "indicatorImobileDeficitare":62.22,"indicatorImobileOprite":99.97,
     "totalAvarii":16,"totalPuncteTermice":1071, ...puncteTermice counts...}

``GET avarii/app/pt/{ptId}`` and ``avarii/app/sector/{n}`` → list of::

    {"id":"uuid","sector":4,"descriere":"...","tip":"Deficienta INC",
     "termenEstimat":null|"ISO","dataIncepere":"ISO",
     "specificatiiExtra":null,"numarBlocuriAfectate":66,"rezolvata":false}

``GET avarii/app/`` additionally carries affected points::

    "puncteAvariate":[{"id","denumire",
        "straziAfectate":[{"numeStrada","descriere"}]}]

``GET strazi/nume/{name}`` → list of::

    {"id":4327,"nume":"Unirii","tip":"Spl","numeCuStrada":"Spl Unirii", ...}

``GET punctetermice/strada/lite/{streetId}`` → list of::

    {"id":"uuid","sector":3,"denumire":"8 Doamna Ghica",
     "strazi":[{"stradaId":4327,"numeStrada":"...","descriere":"bl. ..."}]}
"""

from __future__ import annotations

import asyncio
import logging
import unicodedata
from dataclasses import dataclass, field
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = 30


def normalize_street_query(name: str) -> str:
    """Normalize a street query for ``strazi/nume``.

    The API matches against the diacritics-free name and is case-sensitive to
    lowercase, so ``"V. V. Stanciu"`` returns nothing while ``"v. v. stanciu"``
    matches. Lowercase and strip diacritics so any casing/diacritics work.
    """
    stripped = "".join(
        c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)
    )
    return stripped.lower().strip()


class TermoAlertError(Exception):
    """Base error for the TermoAlert API."""


class TermoAlertAuthError(TermoAlertError):
    """Raised when the API rejects the API key (HTTP 401/403)."""


class TermoAlertConnectionError(TermoAlertError):
    """Raised on network/timeout/5xx problems."""


def _num(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace("%", "").replace(",", "."))
    except ValueError:
        return None


def _pct(part: float | None, total: float | None) -> float | None:
    if part is None or not total:
        return None
    return round(part / total * 100, 2)


@dataclass
class SystemStatus:
    """Normalized view of ``indicatori/live`` (home-screen gauges)."""

    functionare_normala_pct: float | None = None
    deficitare_pct: float | None = None
    oprite_pct: float | None = None
    deficitare_count: int | None = None
    oprite_count: int | None = None
    total_count: int | None = None
    total_avarii: int | None = None
    total_puncte: int | None = None
    deficitare_breakdown: dict[str, float] = field(default_factory=dict)
    oprite_breakdown: dict[str, float] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json(cls, data: Any) -> "SystemStatus":
        if isinstance(data, list) and data:
            data = data[0]
        if not isinstance(data, dict):
            return cls(raw={"_unparsed": data})

        g = lambda k: _num(data.get(k))  # noqa: E731
        total = g("totalImobile")
        defic = g("numarImobileDeficitare")
        oprite = g("numarImobileOprite")

        normal = g("indicatorImobileDeficitare")
        defic_pct = _pct(defic, total)
        oprite_pct = _pct(oprite, total)
        if normal is None and defic_pct is not None:
            normal = round(100 - defic_pct - (oprite_pct or 0), 2)

        def breakdown(prefix: str) -> dict[str, float]:
            out: dict[str, float] = {}
            for label, suffix in (
                ("apa_calda", "ACC"),
                ("caldura", "INC"),
                ("ambele", "ACCINC"),
            ):
                v = _pct(g(f"numarImobile{prefix}{suffix}"), total)
                if v is not None:
                    out[label] = v
            return out

        return cls(
            functionare_normala_pct=normal,
            deficitare_pct=defic_pct,
            oprite_pct=oprite_pct,
            deficitare_count=int(defic) if defic is not None else None,
            oprite_count=int(oprite) if oprite is not None else None,
            total_count=int(total) if total is not None else None,
            total_avarii=int(g("totalAvarii")) if g("totalAvarii") is not None else None,
            total_puncte=(
                int(g("totalPuncteTermice"))
                if g("totalPuncteTermice") is not None
                else None
            ),
            deficitare_breakdown=breakdown("Deficitare"),
            oprite_breakdown=breakdown("Oprite"),
            raw=data,
        )


@dataclass
class Avarie:
    """One outage/incident entry."""

    avarie_id: str | None
    title: str | None
    tip: str | None
    blocks_affected: int | None
    date_start: str | None
    eta: str | None
    extra: str | None
    sector: int | None
    affects_heating: bool
    affects_hotwater: bool
    stopped: bool
    resolved: bool
    affected_points: list[dict[str, Any]]
    raw: dict[str, Any]

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> "Avarie":
        tip = d.get("tip") or ""
        tip_u = tip.upper()
        return cls(
            avarie_id=d.get("id"),
            title=d.get("descriere") or tip,
            tip=tip or None,
            blocks_affected=(
                int(d["numarBlocuriAfectate"])
                if isinstance(d.get("numarBlocuriAfectate"), (int, float))
                else None
            ),
            date_start=d.get("dataIncepere"),
            eta=d.get("termenEstimat"),
            extra=d.get("specificatiiExtra"),
            sector=d.get("sector"),
            affects_heating="INC" in tip_u,
            affects_hotwater="ACC" in tip_u,
            stopped="OPRIRE" in tip_u,
            resolved=bool(d.get("rezolvata", False)),
            affected_points=(
                d["puncteAvariate"]
                if isinstance(d.get("puncteAvariate"), list)
                else []
            ),
            raw=d,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.avarie_id,
            "title": self.title,
            "tip": self.tip,
            "blocks_affected": self.blocks_affected,
            "date_start": self.date_start,
            "eta": self.eta,
            "extra": self.extra,
            "sector": self.sector,
            "affects_heating": self.affects_heating,
            "affects_hotwater": self.affects_hotwater,
            "stopped": self.stopped,
            "resolved": self.resolved,
            "affected_points": self.affected_points,
        }


@dataclass
class Street:
    """A street search result (``strazi/nume``)."""

    street_id: int | None
    label: str | None
    raw: dict[str, Any]

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> "Street":
        return cls(
            street_id=d.get("id"),
            label=d.get("numeCuStrada") or d.get("nume"),
            raw=d,
        )


@dataclass
class MapPoint:
    """A heating point for the map (``punctetermice/localizate``)."""

    name: str | None
    lat: float | None
    lng: float | None
    sector: int | None
    status: str | None
    tip: str | None
    eta: str | None
    avarie_id: str | None

    @property
    def state(self) -> str:
        """ok | deficit | stopped — for marker colour."""
        if not self.avarie_id:
            return "ok"
        tip = (self.tip or "").upper()
        return "stopped" if "OPRIRE" in tip else "deficit"

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> "MapPoint":
        return cls(
            name=(d.get("denumire") or "").strip() or None,
            lat=_num(d.get("latitudine")),
            lng=_num(d.get("longitudine")),
            sector=d.get("sector"),
            status=(d.get("status") or "").strip() or None,
            tip=d.get("tipAvarie"),
            eta=d.get("remediere"),
            avarie_id=d.get("avarieId"),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "lat": self.lat,
            "lng": self.lng,
            "sector": self.sector,
            "status": self.status,
            "tip": self.tip,
            "eta": self.eta,
            "state": self.state,
        }


@dataclass
class PtCandidate:
    """A heating point serving a street (``punctetermice/strada/lite``)."""

    pt_id: str | None
    pt_name: str | None
    sector: int | None
    streets_label: str | None
    raw: dict[str, Any]

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> "PtCandidate":
        strazi = d.get("strazi") if isinstance(d.get("strazi"), list) else []
        label = "; ".join(
            f"{s.get('numeStrada', '')}: {s.get('descriere', '')}".strip(": ")
            for s in strazi
            if isinstance(s, dict)
        )
        return cls(
            pt_id=d.get("id"),
            pt_name=d.get("denumire"),
            sector=d.get("sector"),
            streets_label=label or None,
            raw=d,
        )


class TermoAlertApi:
    """Thin async wrapper over the TermoAlert backend."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        api_key: str,
        api_key_header: str = "apikey",
    ) -> None:
        self._session = session
        self._base = base_url if base_url.endswith("/") else base_url + "/"
        self._headers = {
            api_key_header: api_key,
            "Accept": "application/json",
            "User-Agent": "termoalert-ha",
        }

    async def _get(self, path: str) -> Any:
        url = self._base + path.lstrip("/")
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                resp = await self._session.get(url, headers=self._headers)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise TermoAlertConnectionError(f"Request to {url} failed: {err}") from err

        if resp.status in (401, 403):
            raise TermoAlertAuthError(f"API key rejected (HTTP {resp.status})")
        if resp.status >= 400:
            text = await resp.text()
            raise TermoAlertConnectionError(f"HTTP {resp.status} for {url}: {text[:200]}")
        try:
            return await resp.json(content_type=None)
        except (aiohttp.ClientError, ValueError) as err:
            raise TermoAlertConnectionError(f"Invalid JSON from {url}: {err}") from err

    @staticmethod
    def _as_list(data: Any) -> list[dict[str, Any]]:
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for key in ("data", "items", "result"):
                if isinstance(data.get(key), list):
                    return [x for x in data[key] if isinstance(x, dict)]
            return [data]
        return []

    async def get_system_status(self) -> SystemStatus:
        data = await self._get("indicatori/live")
        _LOGGER.debug("indicatori/live: %s", data)
        return SystemStatus.from_json(data)

    async def get_avarii_for_pt(self, pt_id: str) -> list[Avarie]:
        data = await self._get(f"avarii/app/pt/{pt_id}")
        return [Avarie.from_json(x) for x in self._as_list(data)]

    async def get_avarii_for_sector(self, sector: int | str) -> list[Avarie]:
        data = await self._get(f"avarii/app/sector/{sector}")
        return [Avarie.from_json(x) for x in self._as_list(data)]

    async def get_all_avarii(self) -> list[Avarie]:
        data = await self._get("avarii/app/")
        return [Avarie.from_json(x) for x in self._as_list(data)]

    async def search_streets(self, name: str) -> list[Street]:
        query = normalize_street_query(name)
        data = await self._get(f"strazi/nume/{query}")
        _LOGGER.debug("strazi/nume/%s (from %r): %s", query, name, data)
        return [Street.from_json(x) for x in self._as_list(data)]

    async def get_points_for_street(self, street_id: int | str) -> list[PtCandidate]:
        data = await self._get(f"punctetermice/strada/lite/{street_id}")
        _LOGGER.debug("strada/lite/%s: %s", street_id, data)
        return [PtCandidate.from_json(x) for x in self._as_list(data)]

    async def get_map_points(self) -> list[MapPoint]:
        data = await self._get("punctetermice/localizate")
        return [
            MapPoint.from_json(x)
            for x in self._as_list(data)
            if _num(x.get("latitudine")) and _num(x.get("longitudine"))
        ]
