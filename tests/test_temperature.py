"""Water temperature: the table of HungaroMet and the rating."""
from datetime import datetime, timedelta, timezone
import io
import zipfile

import pytest

from custom_components.vizallas.temperature import (
    _NORMAL, TemperatureError, evaluate_temperature, has_temperature, parse_observations,
)
from custom_components.vizallas.rating import limits_of_day

NOW = datetime(2026, 12, 25, 18, 20, tzinfo=timezone.utc)


def table(*rows, station="36100", header="Time;StationNumber;StationName;t;Q_t;tviz;Q_tviz;EOR"):
    lines = [header, f"{NOW:%Y%m%d%H%M};44527;Budapest;  8.2;    ;  -999;    ;EOR"]
    lines += [f"{t.astimezone(timezone.utc):%Y%m%d%H%M};        {station};Siófok    ;  6.9;    ;  {v};    ;EOR" for t, v in rows]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("HABP_10M_SYNOP.csv", "\n".join(lines))
    return out.getvalue()


def test_table():
    ago = NOW - timedelta(minutes=10)
    assert parse_observations(table((ago, 4.2)), NOW) == (ago, 4.2)
    # the newest row may be without it, and there are impossible values
    assert parse_observations(table((NOW, -999), (ago, 4.2), (NOW, 137.5)), NOW) == (ago, 4.2)
    assert parse_observations(table((ago, -0.3)), NOW)[1] == -0.3
    for bad in (table(), table((NOW, 5), station="1"), table((NOW, 5), header="Time;t"), b"<html>"):
        with pytest.raises(TemperatureError):
            parse_observations(bad, NOW)


def normal(when):
    return [round(v, 1) for v in limits_of_day(_NORMAL, when)]


def test_normal():
    assert len(_NORMAL) == 73 and all(len(r) == 5 and r == sorted(r) for r in _NORMAL)
    assert normal(datetime(2027, 1, 1)) == _NORMAL[0]
    assert normal(datetime(2028, 2, 29)) == normal(datetime(2028, 2, 28))
    assert normal(datetime(2027, 12, 31)) == [0.5, 1.4, 2.1, 3.2, 4.0]  # four fifths of the way to January
    assert 24 < normal(datetime(2027, 7, 25))[2] < 25


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.5, "nagyon_alacsony"), (1.3, "alacsony"), (2.4, "atlagos"), (3.7, "magas"), (4.5, "nagyon_magas")],
)
def test_rating(value, expected):
    assert evaluate_temperature([(NOW, value)])["ertekeles"] == expected


def test_rating_by_the_whole_day():
    start = datetime(2026, 7, 25, 16, tzinfo=timezone.utc)
    points = [(start - timedelta(hours=h), 27.5 if h < 6 else 23.5) for h in range(30, -1, -1)]
    r = evaluate_temperature(points)
    assert (r["ho"], r["napi_atlag"], r["ertekeles"], r["valtozas_24h"]) == (27.5, 24.5, "atlagos", 4.0)
    assert evaluate_temperature(points[-3:])["ertekeles"] == "nagyon_magas"  # no whole day yet
    assert evaluate_temperature([]) is None


def test_which_gauges():
    assert has_temperature({"viz": "Balaton", "nev": "Siófok"})
    assert has_temperature({"viz": "", "nev": "Balatonfüzfő (Balaton)"})
    assert has_temperature({"viz": "", "nev": "Balatonmáriafürdő"})
    assert not has_temperature({"viz": "Duna", "nev": "Budapest"})
    assert not has_temperature({"viz": "", "nev": "Balatonhídvég"})
