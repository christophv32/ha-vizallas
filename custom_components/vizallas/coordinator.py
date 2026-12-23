"""Polls the measurements and watches the alert grades."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import DISCHARGE, LEVEL, TEMPERATURE, WaterApi, WaterApiError
from .const import CONF_STATIONS, DOMAIN, EVENT_GRADE, UPDATE_INTERVAL
from .model import GRADE_TEXT, evaluate, station_label

_LOGGER = logging.getLogger(__name__)


class WaterCoordinator(DataUpdateCoordinator[dict[int, dict[str, Any]]]):
    """Data by station id."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.stations: dict[int, dict[str, Any]] = {s["id"]: s for s in entry.options[CONF_STATIONS]}
        self._api = WaterApi(async_get_clientsession(hass))
        self._store: Store[dict[str, int]] = Store(hass, 1, DOMAIN)
        self._grades: dict[str, int] | None = None

    async def _async_update_data(self) -> dict[int, dict[str, Any]]:
        ids = list(self.stations)
        if self._grades is None:
            self._grades = await self._store.async_load() or {}
        try:
            levels = await self._api.series(ids, LEVEL, 7.1)
        except WaterApiError as err:
            raise UpdateFailed(f"data.vizugy.hu: {err}") from err
        extra: dict[int, dict[int, list]] = {}
        for kind in (TEMPERATURE, DISCHARGE):
            try:
                extra[kind] = await self._api.series(ids, kind, 2.5)
            except WaterApiError as err:  # nice to have
                _LOGGER.debug("No extra data (%s): %s", kind, err)
                extra[kind] = {}
        out: dict[int, dict[str, Any]] = {}
        for sid, info in self.stations.items():
            previous = self._grades.get(str(sid))
            result = evaluate(info, levels.get(sid, []), previous or 0)
            if result is None:
                continue
            for key, kind in (("homerseklet", TEMPERATURE), ("vizhozam", DISCHARGE)):
                points = extra[kind].get(sid)
                result[key] = points[-1][1] if points else None
            out[sid] = result
            self._watch_grade(info, result, previous)
        if not out:
            raise UpdateFailed("data.vizugy.hu: no measurements for the chosen stations")
        return out

    def _watch_grade(self, info: dict[str, Any], result: dict[str, Any], previous: int | None) -> None:
        current, key = result["fokozat"], str(info["id"])
        if current == previous:
            return
        # do not send news from a gauge that stopped days ago
        if dt_util.utcnow() - dt_util.parse_datetime(result["mert"]) > timedelta(hours=26):
            return
        self._grades[key] = current
        self._store.async_delay_save(lambda: dict(self._grades), 1)
        if previous is None and current == 0:
            return  # the first reading, nothing special
        self.hass.bus.async_fire(
            EVENT_GRADE,
            {
                "allomas": info["nev"],
                "viz": info["viz"],
                "nev": station_label({**info, "fkm": None}),
                "szint": result["szint"],
                "valtozas_24h": result["valtozas_24h"],
                "irany": result["irany"],
                "regi": previous or 0,
                "uj": current,
                "uj_szoveg": GRADE_TEXT[current],
                "emelkedett": current > (previous or 0),
            },
        )
