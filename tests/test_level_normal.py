"""The level compared with the usual one at the time of the year."""
from datetime import datetime, timedelta, timezone

from custom_components.vizallas.level_normal import NORMAL, evaluate_level
from custom_components.vizallas.model import station_info
from custom_components.vizallas.stations import STATIONS

WINTER = datetime(2026, 12, 25, 18, tzinfo=timezone.utc)
BALATON = station_info("Balaton átlag|155", {"nev": "Balaton átlag", "lnv": 155})
BUDAPEST = station_info("Budapest|891", {"nev": "Budapest", "lnv": 891})


def test_table():
    known = {f"{name}|{high}": s["lkv"] for (name, high), s in STATIONS.items()}
    assert len(NORMAL) >= 24
    for key, rows in NORMAL.items():
        assert len(rows) == 12 and all(len(r) == 5 and r == sorted(r) for r in rows), key
        assert known[key] - 30 <= min(r[0] for r in rows) and max(r[4] for r in rows) <= int(key.rpartition("|")[2]), key


def test_rating():
    ratings = [evaluate_level(BALATON, [(WINTER, v)])["ertekeles"] for v in (42, 60, 95, 112, 140)]
    assert ratings == ["nagyon_alacsony", "alacsony", "atlagos", "magas", "nagyon_magas"]
    # the same level is very low in June and average in the winter
    assert evaluate_level(BUDAPEST, [(WINTER, 170.0)])["ertekeles"] == "atlagos"
    assert evaluate_level(BUDAPEST, [(datetime(2027, 6, 1, tzinfo=timezone.utc), 170.0)])["ertekeles"] == "nagyon_alacsony"


def test_wind_on_the_lake():
    points = [(WINTER - timedelta(hours=h), 95.0) for h in range(24, 0, -1)] + [(WINTER, 125.0)]
    assert evaluate_level(BALATON, points)["ertekeles"] == "atlagos"


def test_lake_gauge_without_history():
    info = station_info("Balatonmáriafürdő|154", {"nev": "Balatonmáriafürdő", "lnv": 154})
    r = evaluate_level(info, [(WINTER, 49.0)])
    assert (r["ertekeles"], r["szokasos"]) == ("nagyon_alacsony", 95)


def test_unknown_gauge():
    info = station_info("Mintafalva|200", {"nev": "Mintafalva", "lnv": 200})
    assert evaluate_level(info, [(WINTER, 10.0)]) is None
    assert evaluate_level(BALATON, []) is None
