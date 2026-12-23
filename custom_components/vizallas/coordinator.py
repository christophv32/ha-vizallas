"""Reads the feed, collects the history of the chosen gauges and watches the alert grades."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import WaterApiError, fetch_feed
from .const import CONF_STATIONS, DOMAIN, EVENT_GRADE, UPDATE_INTERVAL
from .model import GRADE_TEXT, evaluate, station_label

_LOGGER = logging.getLogger(__name__)
_KEEP = timedelta(days=7, hours=2)
_STOPPED = timedelta(hours=26)  # there are gauges read once a day


class WaterCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Data by gauge key."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.stations: dict[str, dict[str, Any]] = {s["id"]: s for s in entry.options[CONF_STATIONS]}
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._saved: dict[str, Any] | None = None

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        if self._saved is None:
            self._saved = await self._store.async_load() or {}
        history: dict[str, list[list[float]]] = self._saved.setdefault("history", {})
        grades: dict[str, int] = self._saved.setdefault("grades", {})
        now = dt_util.utcnow()
        try:
            feed = await fetch_feed(async_get_clientsession(self.hass), now)
        except WaterApiError as err:
            raise UpdateFailed(f"www.vizugy.hu: {err}") from err
        for key in [k for k in history if k not in self.stations]:
            del history[key]

        out: dict[str, dict[str, Any]] = {}
        for key, info in self.stations.items():
            points = history.setdefault(key, [])
            if reading := feed.get(key):
                stamp = int(reading["ido"].timestamp())
                if not points or stamp > points[-1][0]:
                    points.append([stamp, reading["szint"]])
            oldest = (now - _KEEP).timestamp()
            points[:] = [p for p in points if p[0] >= oldest]
            previous = grades.get(key)
            result = evaluate(
                info, [(datetime.fromtimestamp(t, timezone.utc), v) for t, v in points], previous or 0
            )
            if result is None or now - datetime.fromtimestamp(points[-1][0], timezone.utc) > _STOPPED:
                continue
            out[key] = result
            if result["fokozat"] != previous:
                grades[key] = result["fokozat"]
                # on the first reading only a real alert is news
                if previous is not None or result["fokozat"]:
                    self._tell(info, result, previous or 0)
        self._store.async_delay_save(lambda: self._saved, 1)
        return out

    def _tell(self, info: dict[str, Any], result: dict[str, Any], previous: int) -> None:
        current = result["fokozat"]
        self.hass.bus.async_fire(
            EVENT_GRADE,
            {
                "allomas": info["nev"],
                "viz": info["viz"],
                "nev": station_label({**info, "fkm": None}),
                "szint": result["szint"],
                "valtozas_24h": result["valtozas_24h"],
                "irany": result["irany"],
                "regi": previous,
                "uj": current,
                "uj_szoveg": GRADE_TEXT[current],
                "emelkedett": current > previous,
            },
        )
