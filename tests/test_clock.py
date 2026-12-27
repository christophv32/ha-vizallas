"""The feed has a 12-hour clock without AM or PM."""
from datetime import datetime
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vizallas.api import WaterApiError, parse_feed
from custom_components.vizallas.const import DOMAIN
from custom_components.vizallas.coordinator import WaterCoordinator
from custom_components.vizallas.model import station_info

KEY = "Ercsi|765"
STATION = station_info(KEY, {"nev": "Ercsi", "lnv": 765})


def at(text):
    return datetime.fromisoformat(f"2026-12-{text}").replace(tzinfo=ZoneInfo("Europe/Budapest"))


def feed(clock, level=242, day=27):
    return (
        f"<item><title>Ercsi: {level} cm - LNV: 765 cm</title>"
        f"<pubDate>Sun, {day} Dec 2026 {clock}:00 +0300</pubDate></item>"
    )


@pytest.mark.parametrize(("clock", "now", "expected"), [
    ("9:00", "27 21:58", "27 21:00"),
    ("9:00", "27 09:20", "27 09:00"),
    ("9:00", "27 20:40", "27 09:00"),
    ("12:00", "27 12:20", "27 12:00"),
    ("12:30", "27 00:40", "27 00:30"),
    ("1:00", "27 13:10", "27 13:00"),
    ("21:00", "27 21:58", "27 21:00"),  # if the feed is corrected one day
    ("0:00", "27 00:20", "27 00:00"),
])
def test_time(clock, now, expected):
    assert parse_feed(feed(clock), at(now))[KEY]["ido"] == at(expected)


def test_future():
    with pytest.raises(WaterApiError):
        parse_feed(feed("9:00"), at("27 07:00"))


async def test_a_day(hass: HomeAssistant, monkeypatch, freezer):
    await hass.config.async_set_time_zone("Europe/Budapest")
    coordinator = WaterCoordinator(hass, MockConfigEntry(domain=DOMAIN, options={"stations": [STATION]}))
    for now, clock, level in (
        ("27 09:20", "9:00", 150), ("27 12:20", "12:00", 198), ("27 21:20", "9:00", 242), ("27 23:50", "9:00", 242),
    ):
        freezer.move_to(at(now))

        async def fetch(session, when, text=feed(clock, level)):
            return parse_feed(text, when)

        monkeypatch.setattr("custom_components.vizallas.coordinator.fetch_feed", fetch)
        await coordinator._async_update_data()
    assert [(datetime.fromtimestamp(t, ZoneInfo("Europe/Budapest")).hour, v) for t, v in coordinator._saved["history"][KEY]] == [
        (9, 150), (12, 198), (21, 242)
    ]


async def test_gauge_that_stopped(hass: HomeAssistant, monkeypatch, freezer):
    """Its only reading is from the morning, it must not become an evening one."""
    coordinator = WaterCoordinator(hass, MockConfigEntry(domain=DOMAIN, options={"stations": [STATION]}))

    async def fetch(session, when):
        return parse_feed(feed("9:00", 150), when)

    monkeypatch.setattr("custom_components.vizallas.coordinator.fetch_feed", fetch)
    for now in ("27 09:20", "27 15:20", "27 21:20"):
        freezer.move_to(at(now))
        await coordinator._async_update_data()
    assert [t for t, _ in coordinator._saved["history"][KEY]] == [int(at("27 09:00").timestamp())]


async def test_update_in_the_evening(hass: HomeAssistant, monkeypatch, freezer):
    """Many gauges are read once, in the morning. The history of an older version knows that reading."""
    coordinator = WaterCoordinator(hass, MockConfigEntry(domain=DOMAIN, options={"stations": [STATION]}))
    coordinator._saved = {"history": {KEY: [[int(at("27 07:00").timestamp()), 150.0]]}, "grades": {KEY: 0}}

    async def fetch(session, when):
        return parse_feed(feed("7:00", 150), when)

    monkeypatch.setattr("custom_components.vizallas.coordinator.fetch_feed", fetch)
    for now in ("27 20:00", "27 20:30"):
        freezer.move_to(at(now))
        await coordinator._async_update_data()
    assert [t for t, _ in coordinator._saved["history"][KEY]] == [int(at("27 07:00").timestamp())]
