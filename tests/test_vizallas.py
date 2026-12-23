"""Model, config flow, entities, alert event."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.vizallas.api import LEVEL, SERIES_URL, STATIONS_URL, TEMPERATURE, TOKEN_URL, WaterApiError
from custom_components.vizallas.const import CARD_URL, DOMAIN, EVENT_GRADE
from custom_components.vizallas.model import evaluate, grade, sort_key, station_info, station_label

NOW = datetime(2027, 3, 1, 8, 0, tzinfo=timezone.utc)
RAW = [
    {"Tsz": 2888, "Nev": "Siófok", "MdrNev": "Balaton", "Fkm": 1, "KF1": None, "KF2": None, "KF3": None, "LKV": 16, "LNV": 161},
    {"Tsz": 1026, "Nev": "Budapest", "MdrNev": "Duna  ", "Fkm": 1646.5, "KF1": 620, "KF2": 700, "KF3": 800, "LKV": -2, "LNV": 891},
    {"Tsz": 142300, "Nev": "Balaton átlag", "MdrNev": "Balaton", "Fkm": 0, "KF1": None, "KF2": None, "KF3": None, "LKV": 23, "LNV": 155},
    {"Tsz": 7, "Nev": "Mintafalva", "MdrNev": "Aranypatak", "Fkm": 3, "KF1": 100, "KF2": None, "KF3": None, "LKV": 0, "LNV": 200},
]
DUNA = station_info(RAW[1])


def hours(*values, end=NOW):
    """One measurement an hour, the last one now."""
    return [(end - timedelta(hours=len(values) - 1 - n), float(v)) for n, v in enumerate(values)]


def test_labels_and_order():
    infos = sorted(map(station_info, RAW), key=sort_key)
    assert [station_label(i) for i in infos] == ["Duna – Budapest (1646,5 fkm)", "Balaton – Siófok", "Balaton átlag", "Aranypatak – Mintafalva (3 fkm)"]


@pytest.mark.parametrize(
    ("level", "previous", "expected"),
    [(619, 0, 0), (620, 0, 1), (617, 1, 1), (615, 1, 0), (700, 1, 2), (850, 0, 3), (799, 3, 3), (500, 3, 0)],
)
def test_grade(level, previous, expected):
    assert grade(level, [620, 700, 800], previous) == expected
    assert grade(level, [None, None, None], previous) == 0


def test_evaluate():
    r = evaluate(DUNA, hours(*range(200, 230)))
    assert (r["szint"], r["valtozas_24h"], r["irany"], r["fokozat"], r["kovetkezo_fok"]) == (229, 24, "arad", 0, 620)
    assert len(r["elozmeny"]) == 30
    assert evaluate(DUNA, hours(*range(230, 200, -1)))["irany"] == "apad"
    assert evaluate(DUNA, []) is None
    alone = evaluate(DUNA, hours(200))
    assert alone["valtozas_24h"] is None and alone["irany"] is None


def test_evaluate_daily_and_quarter_hourly():
    lake = station_info(RAW[2])
    daily = [(NOW - timedelta(days=d), 40.0 + (d == 0)) for d in range(6, -1, -1)]
    r = evaluate(lake, daily)
    assert (r["valtozas_24h"], r["irany"]) == (1, "stagnal")
    quarter = [(NOW - timedelta(minutes=15 * n), 43.0) for n in range(200, -1, -1)]
    assert len(evaluate(lake, quarter)["elozmeny"]) <= 52


@pytest.fixture
def service(aioclient_mock, freezer):
    """The three addresses of the service with changeable data."""
    freezer.move_to(NOW)
    data = {"levels": {1026: hours(*range(560, 590)), 142300: hours(40, 41)}, "temp": {1026: hours(4.1)}}

    async def series(method, url, body):
        from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

        source = {LEVEL: data["levels"], TEMPERATURE: data["temp"]}.get(body["adatFajtaKod"], {})
        return AiohttpClientMockResponse(
            method, url,
            json=[
                {"ItemId": i, "TsItemList": [{"UTCTime": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "Adat": v} for t, v in source.get(i, [])] + [{"UTCTime": "2027-03-01T07:59:00Z"}]}
                for i in body["torzsszamList"]
            ],
        )

    aioclient_mock.get(TOKEN_URL, json={"access_token": "x"})
    aioclient_mock.get(STATIONS_URL, json=RAW)
    aioclient_mock.post(SERIES_URL, side_effect=series)
    return data


async def setup(hass, *ids):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"stations": list(ids)})
    await hass.async_block_till_done()
    return result


async def test_entities(hass: HomeAssistant, service):
    assert (await setup(hass, "1026", "142300"))["type"] is FlowResultType.CREATE_ENTRY
    state = hass.states.get("sensor.duna_budapest_water_level")
    assert state.state == "589.0" and state.attributes["valtozas_24h"] == 24
    assert "Országos Vízügyi Főigazgatóság" in state.attributes["attribution"]
    assert hass.states.get("sensor.duna_budapest_water_temperature").state == "4.1"
    assert hass.states.get("binary_sensor.duna_budapest_flood_alert").state == "off"
    assert hass.states.get("sensor.balaton_atlag_water_level").state == "41.0"
    assert hass.states.get("binary_sensor.balaton_atlag_flood_alert") is None


async def test_alert_event(hass: HomeAssistant, service, freezer):
    events = []
    hass.bus.async_listen(EVENT_GRADE, callback(lambda e: events.append(e.data)))
    await setup(hass, "1026")
    assert events == []
    for value in (625, 618, 610):
        freezer.tick(timedelta(minutes=31))
        service["levels"][1026] = service["levels"][1026] + [(datetime.now(timezone.utc), float(value))]
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert [(e["regi"], e["uj"], e["emelkedett"], e["szint"]) for e in events] == [(0, 1, True, 625), (1, 0, False, 610)]
    assert events[0]["nev"] == "Duna – Budapest"


async def test_service_down(hass: HomeAssistant, freezer):
    with patch("custom_components.vizallas.config_flow.WaterApi.stations", side_effect=WaterApiError("x")):
        flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert flow["type"] is FlowResultType.ABORT and flow["reason"] == "cannot_connect"


async def test_options_remove_station(hass: HomeAssistant, service):
    await setup(hass, "1026", "142300")
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(flow["flow_id"], {"stations": ["142300"]})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.duna_budapest_water_level") is None
    assert hass.states.get("sensor.balaton_atlag_water_level").state == "41.0"


async def test_card_served(hass: HomeAssistant, hass_client, service):
    await setup(hass, "1026")
    assert (await (await hass_client()).get(CARD_URL)).status == 200
