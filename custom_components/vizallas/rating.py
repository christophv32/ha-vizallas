"""Low, average or high for the time of the year? Used for the level and for the temperature."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .model import Point

RATING_TEXT = {
    "nagyon_alacsony": "Nagyon alacsony", "alacsony": "Alacsony", "atlagos": "Átlagos",
    "magas": "Magas", "nagyon_magas": "Nagyon magas",
}


def limits_of_day(rows: list[list[float]], when: datetime) -> list[float]:
    """Five percentiles for the day: the rows are at equal distances from 1 January, going round the year."""
    day = when.replace(year=2001, day=min(when.day, 28) if when.month == 2 else when.day).timetuple().tm_yday - 1
    position = day * len(rows) / 365
    n = int(position)
    return [x + (y - x) * (position - n) for x, y in zip(rows[n], rows[(n + 1) % len(rows)], strict=True)]


def daily_mean(points: list[Point]) -> float | None:
    """Mean of the last 24 hours, if there are measurements from most of the day."""
    last = points[-1][0]
    day = [p for p in points if p[0] > last - timedelta(hours=24)]
    return sum(p[1] for p in day) / len(day) if day[-1][0] - day[0][0] >= timedelta(hours=18) else None


def rate(value: float, limits: list[float], digits: int) -> dict[str, Any]:
    """The limits are the 10th, 25th, 50th, 75th and 90th percentile."""
    low, below, median, above, high = (round(v, digits) for v in limits)
    rating = (
        "nagyon_alacsony" if value < low else "alacsony" if value < below
        else "nagyon_magas" if value > high else "magas" if value > above else "atlagos"
    )
    return {
        "ertekeles": rating,
        "ertekeles_szoveg": RATING_TEXT[rating],
        "szokasos": median,
        "szokasos_tol": below,
        "szokasos_ig": above,
        "ritka_alatt": low,
        "ritka_felett": high,
        "elteres": round(value - median, digits),
    }
