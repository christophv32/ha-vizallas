"""Reads the feed, collects the history of the chosen gauges and watches the alert grades."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import WaterApiError, fetch_feed
from .const import CONF_STATIONS, DOMAIN, EVENT_GRADE, UPDATE_INTERVAL
from .level_normal import evaluate_level
from .model import GRADE_TEXT, evaluate, station_label
from .temperature import TemperatureError, evaluate_temperature, fetch_temperature, has_temperature

_LOGGER = logging.getLogger(__name__)
_KEEP = timedelta(days=7, hours=2)
_STOPPED = timedelta(hours=26)  # there are gauges read once a day
_TEMP_STOPPED = timedelta(hours=6)


class WaterCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Data by gauge key."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.stations: dict[str, dict[str, Any]] = {s["id"]: s for s in entry.options[CONF_STATIONS]}
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._saved: dict[str, Any] | None = None
        self.temperature: dict[str, Any] | None = None  # Lake Balaton, None if there is no fresh reading
        self._temp_failed = False
        self._feed_failed = False
        # www.vizugy.hu sends a session cookie. Once the server loses that session, it can answer with an error 500
        # to everyone who still sends the cookie, and the shared session would send it until a restart.
        self._feed_session = async_create_clientsession(hass, cookie_jar=aiohttp.DummyCookieJar())

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        if self._saved is None:
            self._saved = await self._store.async_load() or {}
        history: dict[str, list[list[float]]] = self._saved.setdefault("history", {})
        grades: dict[str, int] = self._saved.setdefault("grades", {})
        seen: dict[str, list[Any]] = self._saved.setdefault("seen", {})
        now = dt_util.utcnow()
        try:
            feed = await fetch_feed(self._feed_session, now)
            self._feed_failed = False
        except WaterApiError as err:
            if not any(history.get(key) for key in self.stations):
                raise UpdateFailed(f"www.vizugy.hu: {err}") from err
            if not self._feed_failed:  # the last readings stay until they are too old
                _LOGGER.warning("No new water levels from www.vizugy.hu: %s", err)
            self._feed_failed = True
            feed = {}
        for key in [k for k in history if k not in self.stations]:
            del history[key]
            seen.pop(key, None)

        out: dict[str, dict[str, Any]] = {}
        for key, info in self.stations.items():
            points = history.setdefault(key, [])
            if reading := feed.get(key):
                stamp = int(reading["ido"].timestamp())
                # The morning reading of a gauge that sends nothing more would look like an evening one after 12 hours
                # (see _read_time), so the same text with the same level is the same reading.
                now_seen = [reading["nyers"], reading["szint"]]
                # history from before 0.2.2 has no text: there the morning reading itself tells it
                known = seen[key] == now_seen if key in seen else [stamp - 12 * 3600, reading["szint"]] in points[-1:]
                if not known and (not points or stamp > points[-1][0]):
                    points.append([stamp, reading["szint"]])
                seen[key] = now_seen
            oldest = (now - _KEEP).timestamp()
            points[:] = [p for p in points if p[0] >= oldest]
            previous = grades.get(key)
            result = evaluate(
                info, [(datetime.fromtimestamp(t, timezone.utc), v) for t, v in points], previous or 0
            )
            if result is None or now - datetime.fromtimestamp(points[-1][0], timezone.utc) > _STOPPED:
                continue
            out[key] = result
            result["ertekeles"] = evaluate_level(info, [(dt_util.as_local(dt_util.utc_from_timestamp(t)), v) for t, v in points])
            if result["fokozat"] != previous:
                grades[key] = result["fokozat"]
                # on the first reading only a real alert is news
                if previous is not None or result["fokozat"]:
                    self._tell(info, result, previous or 0)
        if any(has_temperature(info) for info in self.stations.values()):
            await self._update_temperature(now)
        self._store.async_delay_save(lambda: self._saved, 1)
        return out

    async def _update_temperature(self, now: datetime) -> None:
        """Another source: if it is down, the water levels still have to work."""
        points: list[list[float]] = self._saved.setdefault("temperature", [])
        try:
            when, value = await fetch_temperature(async_get_clientsession(self.hass), now)
        except TemperatureError as err:
            if not self._temp_failed:
                _LOGGER.warning("No water temperature from odp.met.hu: %s", err)
            self._temp_failed = True
        else:
            self._temp_failed = False
            if not points or when.timestamp() > points[-1][0]:
                points.append([int(when.timestamp()), value])
        points[:] = [p for p in points if p[0] >= (now - _KEEP).timestamp()]
        fresh = bool(points) and now.timestamp() - points[-1][0] <= _TEMP_STOPPED.total_seconds()
        self.temperature = (
            evaluate_temperature([(dt_util.as_local(dt_util.utc_from_timestamp(t)), v) for t, v in points])
            if fresh else None
        )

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
