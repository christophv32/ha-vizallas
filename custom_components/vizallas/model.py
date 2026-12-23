"""What the raw data means (no Home Assistant imports, so it is easy to test)."""
from __future__ import annotations

from datetime import datetime, timedelta
import re
from typing import Any

from .stations import STATIONS

GRADE_TEXT = {0: "nincs", 1: "I. fok", 2: "II. fok", 3: "III. fok"}
TREND_RISING, TREND_FALLING, TREND_STEADY = "arad", "apad", "stagnal"
_HYSTERESIS = 5  # cm, so that a level wavering around a limit does not send a message every hour

Point = tuple[datetime, float]


def station_info(key: str, reading: dict[str, Any]) -> dict[str, Any]:
    """What is known about a gauge; stored with the settings."""
    name, _, record = key.rpartition("|")
    known = STATIONS.get((name, int(record)), {})
    return {
        "id": key,
        "nev": reading["nev"],
        "viz": known.get("viz", ""),
        "fkm": known.get("fkm"),
        "fokok": known.get("fokok", [None, None, None]),
        "lkv": known.get("lkv"),
        "lnv": reading["lnv"],
    }


def station_label(info: dict[str, Any]) -> str:
    """``Duna – Budapest (1646,5 fkm)``; the name alone if it already has the water in it."""
    name, water = info["nev"], info["viz"]
    label = name if not water or water.lower() in re.split(r"[\s,]+", name.lower()) else f"{water} – {name}"
    return f"{label} ({info['fkm']:g} fkm)".replace(".", ",") if info["fkm"] else label


def sort_key(info: dict[str, Any]) -> tuple[Any, ...]:
    """The big three first, downstream."""
    order = {"duna": 0, "tisza": 1, "balaton": 2, "velencei-tó": 3}
    water = info["viz"].lower()
    return (order.get(water, 9), water or "zz", -(info["fkm"] or 0), info["nev"])


def grade(level: float, limits: list[float | None], previous: int = 0) -> int:
    """Flood alert grade (0-3) by the level."""
    for n in (3, 2, 1):
        limit = limits[n - 1]
        if limit is not None and (level >= limit or (previous >= n and level > limit - _HYSTERESIS)):
            return n
    return 0


def _value_before(points: list[Point], at: datetime, tolerance: timedelta) -> float | None:
    """The measurement closest to the time."""
    best = min(points, key=lambda p: abs(p[0] - at))
    return best[1] if abs(best[0] - at) <= tolerance else None


def hourly(points: list[Point]) -> list[list[float]]:
    """At most one point an hour as [unix time, value], for the chart."""
    out: dict[int, list[float]] = {}
    for when, value in points:
        stamp = int(when.timestamp())
        out[stamp // 3600] = [stamp, value]
    return [out[k] for k in sorted(out)]


def evaluate(info: dict[str, Any], points: list[Point], previous_grade: int = 0) -> dict[str, Any] | None:
    """Level, change, trend and alert grade."""
    if not points:
        return None
    when, level = points[-1]
    day_ago = _value_before(points[:-1], when - timedelta(hours=24), timedelta(hours=3)) if points[:-1] else None
    # six hours for the rivers, a day where there is one measurement a day
    recent = _value_before(points[:-1], when - timedelta(hours=6), timedelta(hours=2)) if points[:-1] else None
    base = recent if recent is not None else day_ago
    trend = None
    if base is not None:
        # wind makes the lakes swing by a few cm
        limit = 4 if "balaton" in info["viz"].lower() and recent is not None else 2
        diff = level - base
        trend = TREND_RISING if diff >= limit else TREND_FALLING if diff <= -limit else TREND_STEADY
    now_grade = grade(level, info["fokok"], previous_grade)
    upcoming = next((limit for limit in info["fokok"] if limit is not None and limit > level), None)
    return {
        "szint": level,
        "mert": when.isoformat(),
        "valtozas_24h": None if day_ago is None else round(level - day_ago, 1),
        "irany": trend,
        "fokozat": now_grade,
        "kovetkezo_fok": upcoming,
        "elozmeny": hourly(points),
    }
