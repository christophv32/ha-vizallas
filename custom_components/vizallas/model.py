"""What the raw data means (no Home Assistant imports, so it is easy to test)."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

GRADE_TEXT = {0: "nincs", 1: "I. fok", 2: "II. fok", 3: "III. fok"}
TREND_RISING, TREND_FALLING, TREND_STEADY = "arad", "apad", "stagnal"
_HYSTERESIS = 5  # cm, so that a level wavering around a limit does not send a message every hour

Point = tuple[datetime, float]


def station_info(raw: dict[str, Any]) -> dict[str, Any]:
    """The fields we need, stored with the settings so that a restart does not need the list."""
    water = (raw.get("MdrNev") or "").strip()
    return {
        "id": int(raw["Tsz"]),
        "nev": (raw.get("Nev") or "").strip(),
        "viz": water,
        "fkm": raw.get("Fkm") or None,
        "fokok": [raw.get("KF1"), raw.get("KF2"), raw.get("KF3")],
        "lkv": raw.get("LKV"),
        "lnv": raw.get("LNV"),
        "lat": raw.get("Lat"),
        "lon": raw.get("Lon"),
        "vizig": raw.get("Vizig"),
    }


def station_label(info: dict[str, Any]) -> str:
    """``Duna – Budapest (1646,5 fkm)``; the name alone if it already has the water in it."""
    name, water = info["nev"], info["viz"]
    label = name if not water or water.lower() in name.lower() else f"{water} – {name}"
    is_lake = "balaton" in water.lower() or "-tó" in water.lower()
    return f"{label} ({info['fkm']:g} fkm)".replace(".", ",") if info["fkm"] and not is_lake else label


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
