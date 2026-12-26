"""The feed is read without cookies: the server fails for those who send back the cookie of a lost session."""
from unittest.mock import patch

import aiohttp
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vizallas import config_flow
from custom_components.vizallas.const import DOMAIN
from custom_components.vizallas.coordinator import WaterCoordinator


async def test_no_cookies(hass: HomeAssistant):
    coordinator = WaterCoordinator(hass, MockConfigEntry(domain=DOMAIN, options={"stations": []}))
    assert isinstance(coordinator._feed_session.cookie_jar, aiohttp.DummyCookieJar)


async def test_no_cookies_in_the_settings(hass: HomeAssistant):
    sessions = []

    async def fetch(session, now):
        assert isinstance(session.cookie_jar, aiohttp.DummyCookieJar) and not session.closed
        sessions.append(session)
        return {}

    with patch.object(config_flow, "fetch_feed", fetch):
        assert await config_flow._load(hass) == {}
    assert sessions[0].closed  # but the shared connection of Home Assistant stays open
