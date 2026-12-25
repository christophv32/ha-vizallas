"""Water temperature of Lake Balaton, and whether it is low, average or high for the time of the year.

Source: open data of HungaroMet, odp.met.hu (free to use with the source named). Its station at Siófok is
the only one that measures the water. No Home Assistant imports, so it is easy to test.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import io
import re
from typing import Any
import zipfile

import aiohttp

from .model import Point, _value_before
from .rating import daily_mean, limits_of_day, rate

TEMP_URL = (
    "https://odp.met.hu/weather/weather_reports/synoptic/hungary/10_minutes/csv/HABP_10M_SYNOP_LATEST.csv.zip"
)
TEMP_ATTRIBUTION = "Adatbázis: Meteorológiai Adattár, HungaroMet Nonprofit Zrt. (odp.met.hu)"
TEMP_PLACE = "Siófok"
_STATION = "36100"
_TIMEOUT = aiohttp.ClientTimeout(total=60)
_MAX_SIZE = 20_000_000

# Processed data, computed from the measurements of HungaroMet (Meteorológiai Adattár, HungaroMet Nonprofit Zrt.).
# Daily means of Siófok, 2002-2025: the 10th, 25th, 50th, 75th and 90th percentile for every fifth day
# from 1 January, each from the 21 days around it.
_NORMAL = [[float(v) for v in row.split(",")] for row in (
    "0.5,1.4,2.1,3.2,4;0.2,1.3,1.8,2.9,3.9;0.1,1.2,1.7,2.7,4.1;0.1,1.1,1.7,2.6,4.1;"
    "0.1,1.1,1.7,2.4,3.5;0.1,1.1,1.8,2.6,3.6;0.2,1.2,2,2.9,3.7;0.4,1.2,2.1,3.1,4.1;"
    "0.6,1.4,2.2,3.5,4.8;0.7,1.4,2.5,3.8,5.2;0.8,1.5,2.9,4.7,5.6;1.2,1.8,3.5,5.3,6.2;"
    "1.4,2.2,4.4,5.9,6.9;1.5,2.8,5,6.4,7.8;2,3.6,5.8,7.2,8.9;2.6,4.6,6.4,8.1,9.5;"
    "3.6,5.4,7.3,9,10.1;4.6,6.3,8.3,9.8,11.3;5.3,7.3,9,10.7,12.5;6.5,8.3,9.8,11.6,13.3;"
    "7.7,9.2,10.8,12.6,14.1;8.5,9.8,11.8,13.5,14.9;9.6,11.1,12.9,14.7,15.9;10.7,12.2,14,15.4,17.3;"
    "12,13.5,15,16.8,18.8;13.1,14.5,16,17.9,19.7;13.9,15.1,16.8,18.9,20.1;14.4,15.7,17.4,19.4,20.9;"
    "14.9,16.3,18.3,20,21.8;15.2,16.6,19,21,22.3;16,17.6,19.9,21.9,23.4;16.5,18.6,21.1,22.7,24.4;"
    "17.6,20.2,22,23.5,25;19.3,21,22.7,24.2,25.8;20.3,21.6,23.2,24.9,26.1;20.5,22,23.5,25.1,26.1;"
    "20.5,22.3,23.9,25.3,26.3;20.7,22.3,23.9,25.4,26.3;21.1,22.5,23.9,25.4,26.6;21.2,22.8,24.1,25.8,27.1;"
    "21.2,22.8,24.5,25.9,27.1;21.5,23.1,24.7,26,27.1;21.7,23.2,24.6,26,27;21.3,22.9,24.4,25.7,26.8;"
    "21.4,22.8,24.1,25.7,26.8;21.2,22.5,23.9,25.6,26.6;21,22.2,23.7,25.2,26.3;20.7,21.8,23.3,24.8,26.1;"
    "19.9,21.2,22.6,24.2,25.4;18.7,20.4,22,23.3,24.7;17.3,19.3,21.3,22.6,23.8;16,18.2,20,22.1,22.8;"
    "15,16.8,19.1,21,22.4;14.3,15.9,17.9,19.6,21.4;13.6,14.8,16.8,18.8,20.1;12.9,14.2,15.9,17.5,19.1;"
    "11.9,13.1,14.8,16.6,18.2;11,12.2,13.8,15.4,17;10.4,11.6,12.9,14.7,15.7;9.2,10.7,12.2,13.8,15.2;"
    "8.5,10,11.7,13,14.4;7.8,9,10.7,12.3,13.6;6.7,8.2,9.7,11.3,12.9;5.7,7.3,8.9,10.2,12;"
    "4.3,6.3,7.8,9.3,10.5;3.5,4.7,6.8,8.4,9.7;3,3.9,5.7,7.6,8.8;2.6,3.5,4.5,6.3,7.8;"
    "2.1,3,4,4.9,7;1.6,2.4,3.6,4.4,5.6;1.3,2,3,4,4.8;1,1.6,2.5,3.6,4.2;"
    "0.7,1.4,2.3,3.3,4"
).split(";")]


class TemperatureError(Exception):
    """The file did not arrive or is not usable."""


# Gauges on the lake that are not in stations.py; the names alone do not tell, there are brooks, too
_ON_THE_LAKE = {"balatonmáriafürdő", "balatonszemes", "keszthely"}


def has_temperature(info: dict[str, Any]) -> bool:
    """The gauges of Lake Balaton."""
    name = info["nev"].lower()
    return info["viz"].lower() == "balaton" or name in _ON_THE_LAKE or bool(re.search(r"\bbalaton\b", name))


def parse_observations(data: bytes, now: datetime) -> Point:
    """The latest water temperature in the zipped table (the newest row may come without it)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entry = archive.infolist()[0]
            if entry.file_size > _MAX_SIZE:
                raise TemperatureError("the file is too large")
            lines = archive.read(entry).decode("utf-8", errors="replace").splitlines()
    except (zipfile.BadZipFile, IndexError) as err:
        raise TemperatureError(f"not a zip file: {err}") from err
    header = [c.strip() for c in lines[0].split(";")] if lines else []
    try:
        station, time, column = (header.index(c) for c in ("StationNumber", "Time", "tviz"))
    except ValueError as err:
        raise TemperatureError("the table has changed") from err
    best: Point | None = None
    for line in lines[1:]:
        cells = [c.strip() for c in line.split(";")]
        if len(cells) <= column or cells[station] != _STATION:
            continue
        try:
            when = datetime.strptime(cells[time], "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
            value = float(cells[column])
        except ValueError:
            continue
        # -999 is a missing value, and there are a few impossible ones, too
        if -2 <= value <= 36 and when <= now + timedelta(hours=1) and (best is None or when > best[0]):
            best = (when, value)
    if best is None:
        raise TemperatureError("no water temperature in the file")
    return best


async def fetch_temperature(session: aiohttp.ClientSession, now: datetime) -> Point:
    try:
        async with session.get(TEMP_URL, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            data = await resp.read()
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise TemperatureError(f"{type(err).__name__}: {err}") from err
    return parse_observations(data, now)


def evaluate_temperature(points: list[Point]) -> dict[str, Any] | None:
    """Value, daily change and what it means at this time of the year."""
    if not points:
        return None
    when, value = points[-1]
    # the normal is made of daily means, so a warm afternoon should not count as a warm lake
    mean = daily_mean(points)
    before = _value_before(points[:-1], when - timedelta(hours=24), timedelta(hours=3)) if points[:-1] else None
    return {
        "ho": value,
        "mert": when.isoformat(),
        "valtozas_24h": None if before is None else round(value - before, 1),
        "napi_atlag": None if mean is None else round(mean, 1),
        **rate(value if mean is None else mean, limits_of_day(_NORMAL, when), 1),
    }
