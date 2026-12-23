"""Client for the open data service of the Hungarian water authority (data.vizugy.hu).

The data is free to use with the source named. It is raw, unverified measurement data.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp

TOKEN_URL = "https://data.vizugy.hu/AuthApi/auth/token"
STATIONS_URL = "https://vmservice.vizugy.hu/vraquery/Vra/InternetVmo/11/false"
SERIES_URL = "https://vmservice.vizugy.hu/vraquery/TS/TsShortList"

LEVEL = 68  # cm
DISCHARGE = 87  # m3/s
TEMPERATURE = 85  # °C

_TIMEOUT = aiohttp.ClientTimeout(total=45)
_TOKEN_LIFE = timedelta(minutes=10)  # valid for 15
_LOCAL = ZoneInfo("Europe/Budapest")


class WaterApiError(Exception):
    """The service did not answer or the answer is not usable."""


class WaterApi:
    """Stations and time series."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._token = ""
        self._token_at: datetime | None = None

    async def _headers(self) -> dict[str, str]:
        now = datetime.now(tz=_LOCAL)
        if not self._token_at or now - self._token_at > _TOKEN_LIFE:
            async with self._session.get(TOKEN_URL, timeout=_TIMEOUT) as resp:
                resp.raise_for_status()
                self._token = (await resp.json(content_type=None))["access_token"]
            self._token_at = now
        return {"Authorization": f"Bearer {self._token}"}

    async def _request(self, method: str, url: str, **kwargs: Any) -> Any:
        try:
            async with self._session.request(
                method, url, headers=await self._headers(), timeout=_TIMEOUT, **kwargs
            ) as resp:
                if resp.status in (401, 403):
                    self._token_at = None
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, TypeError, ValueError) as err:
            raise WaterApiError(f"{type(err).__name__}: {err}") from err

    async def stations(self) -> list[dict[str, Any]]:
        """All surface water gauges."""
        data = await self._request("GET", STATIONS_URL)
        if not isinstance(data, list) or not data:
            raise WaterApiError("empty station list")
        return data

    async def series(self, ids: list[int], kind: int, days: float) -> dict[int, list[tuple[datetime, float]]]:
        """Measurements by station, the oldest first."""
        now = datetime.now(tz=_LOCAL)
        fmt = "%Y-%m-%d %H:%M:%S"
        body = {
            "torzsszamList": ids,
            "adatFajtaKod": kind,
            "adatTipusKod": 100,
            "startTime": (now - timedelta(days=days)).strftime(fmt),
            "endTime": now.strftime(fmt),
            "dataExtFilter": None,
            "valueFilter": "Relativ",
            "amKodFilter": [0],
        }
        data = await self._request("POST", SERIES_URL, json=body)
        out: dict[int, list[tuple[datetime, float]]] = {}
        for item in data or []:
            points = [
                (datetime.fromisoformat(p["UTCTime"].replace("Z", "+00:00")), float(p["Adat"]))
                for p in item.get("TsItemList") or []
                if p.get("Adat") is not None and p.get("UTCTime")
            ]
            out[int(item["ItemId"])] = sorted(points)
        return out
