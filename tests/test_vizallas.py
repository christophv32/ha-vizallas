"""Feed, model, config flow, entities, alert event."""
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from zoneinfo import ZoneInfo

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.vizallas.api import FEED_URL, WaterApiError, parse_feed
from custom_components.vizallas.const import CARD_URL, DOMAIN, EVENT_GRADE
from custom_components.vizallas.model import evaluate, grade, sort_key, station_info, station_label
from custom_components.vizallas.stations import STATIONS
from custom_components.vizallas.temperature import TEMP_URL

from .test_temperature import table

NOW = datetime(2027, 3, 1, 8, 0, tzinfo=timezone.utc)
BUDAPEST, BALATON, BROOK = "Budapest|891", "Balaton átlag|155", "Mintafalva, híd &amp; zsilip|200"


def stamp(when, offset="+0100"):
    """Hungarian wall time with the offset that the feed happens to write after it."""
    return format_datetime(when.astimezone(ZoneInfo("Europe/Budapest")))[:-5] + offset


def feed(when=NOW, offset="+0100", **levels):
    values = {BUDAPEST: 589, BALATON: 41, BROOK: -5, "Zalaegerszeg|417": 24, "Zalaegerszeg|500": 99, "Mérő|0": 7, **levels}
    items = "".join(
        f"<item>\t<title>{k.split('|')[0]}: {v} cm - LNV: {k.split('|')[1]} cm</title><link>http://www.vizugy.hu</link>"
        f"<pubDate>{stamp(when, offset)}</pubDate><description>{v} cm</description></item>"
        for k, v in values.items()
    )
    return (
        "<rss><channel><title>Vízügyi honlap - Fontosabb vízmércék vízállásai</title>"
        f"{items}<item><title>Üres:  cm - LNV: 909 cm</title><pubDate>{stamp(when, offset)}</pubDate></item></channel></rss>"
    )


def hours(*values, end=NOW):
    """One measurement an hour, the last one now."""
    return [(end - timedelta(hours=len(values) - 1 - n), float(v)) for n, v in enumerate(values)]


def test_feed():
    data = parse_feed(feed(), NOW)
    assert data[BUDAPEST]["szint"] == 589 and data[BUDAPEST]["ido"] == NOW
    assert data["Mintafalva, híd & zsilip|200"]["szint"] == -5
    assert data["Mérő|0"]["lnv"] is None
    assert parse_feed(feed(offset="+0300"), NOW)[BUDAPEST]["ido"] == NOW
    assert len(data) == 6  # the empty one is left out, the two of the same name are both there
    one_digit = "<item><title>Vác: 98 cm - LNV: 804 cm</title><pubDate>Mon, 01 Mar 2027 9:00:00 +0100</pubDate></item>"
    assert parse_feed(one_digit, NOW)["Vác|804"]["ido"] == NOW
    with pytest.raises(WaterApiError):
        parse_feed("<html>", NOW)


def test_station_table():
    assert STATIONS[("Budapest", 891)] == {"viz": "Duna", "fkm": 1646.5, "fokok": [620, 700, 800], "lkv": -2}
    for (name, high), s in STATIONS.items():
        limits = [k for k in s["fokok"] if k is not None]
        assert limits == sorted(limits) and len(limits) in (0, 3), name
        assert s["lkv"] < high, name


def test_labels_and_order():
    data = parse_feed(feed(), NOW)
    infos = sorted((station_info(k, r) for k, r in data.items()), key=sort_key)
    assert [station_label(i) for i in infos] == [
        "Duna – Budapest (1646,5 fkm)", "Balaton átlag", "Zala – Zalaegerszeg (78,3 fkm)",
        "Mintafalva, híd & zsilip", "Mérő", "Zalaegerszeg",
    ]


@pytest.mark.parametrize(
    ("level", "previous", "expected"),
    [(619, 0, 0), (620, 0, 1), (617, 1, 1), (615, 1, 0), (700, 1, 2), (850, 0, 3), (799, 3, 3), (500, 3, 0)],
)
def test_grade(level, previous, expected):
    assert grade(level, [620, 700, 800], previous) == expected
    assert grade(level, [None, None, None], previous) == 0


def test_evaluate():
    info = station_info(BUDAPEST, {"nev": "Budapest", "lnv": 891})
    r = evaluate(info, hours(*range(200, 230)))
    assert (r["szint"], r["valtozas_24h"], r["irany"], r["fokozat"], r["kovetkezo_fok"]) == (229, 24, "arad", 0, 620)
    assert len(r["elozmeny"]) == 30
    assert evaluate(info, hours(*range(230, 200, -1)))["irany"] == "apad"
    assert evaluate(info, []) is None
    alone = evaluate(info, hours(200))
    assert alone["valtozas_24h"] is None and alone["irany"] is None


def test_evaluate_daily():
    lake = station_info(BALATON, {"nev": "Balaton átlag", "lnv": 155})
    daily = [(NOW - timedelta(days=d), 40.0 + (d == 0)) for d in range(6, -1, -1)]
    r = evaluate(lake, daily)
    assert (r["valtozas_24h"], r["irany"]) == (1, "stagnal")


@pytest.fixture(autouse=True)
def no_temperature(aioclient_mock):
    aioclient_mock.get(TEMP_URL, status=503)


async def setup(hass, *keys):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"stations": list(keys)})
    await hass.async_block_till_done()
    return result


async def later(hass, freezer, mock, delta=timedelta(minutes=61), temperature=None, **levels):
    freezer.tick(delta)
    mock.clear_requests()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    mock.get(FEED_URL, text=feed(now, **levels))
    if temperature is None:
        mock.get(TEMP_URL, status=503)
    else:
        mock.get(TEMP_URL, content=table((now, temperature)))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_entities_and_history(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to(NOW)
    aioclient_mock.get(FEED_URL, text=feed())
    assert (await setup(hass, BUDAPEST, BALATON))["type"] is FlowResultType.CREATE_ENTRY
    state = hass.states.get("sensor.duna_budapest_water_level")
    assert state.state == "589.0" and state.attributes["valtozas_24h"] is None
    assert "www.vizugy.hu" in state.attributes["attribution"]
    assert hass.states.get("binary_sensor.duna_budapest_flood_alert").state == "off"
    assert hass.states.get("binary_sensor.balaton_atlag_flood_alert") is None
    for n in range(24):
        await later(hass, freezer, aioclient_mock, **{BUDAPEST: 590 + n})
    state = hass.states.get("sensor.duna_budapest_water_level")
    assert (state.state, state.attributes["valtozas_24h"], state.attributes["irany"]) == ("613.0", 24, "arad")
    assert len(state.attributes["elozmeny"]) == 25


async def test_alert_event(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to(NOW)
    aioclient_mock.get(FEED_URL, text=feed())
    events = []
    hass.bus.async_listen(EVENT_GRADE, callback(lambda e: events.append(e.data)))
    await setup(hass, BUDAPEST)
    assert events == []
    for value in (625, 618, 610):
        await later(hass, freezer, aioclient_mock, **{BUDAPEST: value})
    assert [(e["regi"], e["uj"], e["emelkedett"], e["szint"]) for e in events] == [(0, 1, True, 625), (1, 0, False, 610)]
    assert events[0]["nev"] == "Duna – Budapest"


async def test_stopped_gauge_is_unavailable(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to(NOW)
    aioclient_mock.get(FEED_URL, text=feed())
    await setup(hass, BUDAPEST)
    freezer.tick(timedelta(hours=27))  # the feed still shows yesterday's reading
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.duna_budapest_water_level").state == "unavailable"


async def test_service_down(hass: HomeAssistant, aioclient_mock):
    aioclient_mock.get(FEED_URL, status=503)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert flow["type"] is FlowResultType.ABORT and flow["reason"] == "cannot_connect"


async def test_options_remove_station(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to(NOW)
    aioclient_mock.get(FEED_URL, text=feed())
    await setup(hass, BUDAPEST, BALATON)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(flow["flow_id"], {"stations": [BALATON]})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.duna_budapest_water_level") is None
    assert hass.states.get("sensor.balaton_atlag_water_level").state == "41.0"


async def test_card_served(hass: HomeAssistant, hass_client, aioclient_mock, freezer):
    freezer.move_to(NOW)
    aioclient_mock.get(FEED_URL, text=feed())
    await setup(hass, BUDAPEST)
    assert (await (await hass_client()).get(CARD_URL)).status == 200


async def test_water_temperature(hass: HomeAssistant, aioclient_mock, freezer):
    freezer.move_to(NOW)
    aioclient_mock.get(FEED_URL, text=feed())
    await setup(hass, BUDAPEST, BALATON)
    sensor = "sensor.balaton_atlag_water_temperature"
    # its source is down: the levels work without it
    assert hass.states.get(sensor).state == "unavailable"
    assert hass.states.get("sensor.balaton_atlag_water_level").state == "41.0"
    assert hass.states.get("sensor.duna_budapest_water_temperature") is None
    await later(hass, freezer, aioclient_mock, temperature=9.4)
    state = hass.states.get(sensor)
    assert (state.state, state.attributes["ertekeles_szoveg"], state.attributes["meroallomas"]) == ("9.4", "Nagyon magas", "Siófok")
    assert "HungaroMet" in state.attributes["attribution"]
    await later(hass, freezer, aioclient_mock)
    assert hass.states.get(sensor).state == "9.4"  # one failure does not matter
    await later(hass, freezer, aioclient_mock, delta=timedelta(hours=7))
    assert hass.states.get(sensor).state == "unavailable"


async def test_last_reading_stays_during_an_outage(hass: HomeAssistant, aioclient_mock, freezer, caplog):
    freezer.move_to(NOW)
    aioclient_mock.get(FEED_URL, text=feed())
    await setup(hass, BUDAPEST)
    aioclient_mock.clear_requests()
    aioclient_mock.get(FEED_URL, status=500)
    aioclient_mock.get(TEMP_URL, status=503)
    sensor = "sensor.duna_budapest_water_level"
    for _ in range(3):
        freezer.tick(timedelta(hours=8))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert hass.states.get(sensor).state == "589.0"
    assert caplog.text.count("No new water levels") == 1
    freezer.tick(timedelta(hours=3))  # too old
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "unavailable"
