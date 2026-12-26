"""Config flow: choose the gauges from the feed of the water authority."""
from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.util import dt as dt_util

from .api import WaterApiError, fetch_feed
from .const import CONF_STATIONS, DOMAIN
from .model import sort_key, station_info, station_label

_LOGGER = logging.getLogger(__name__)


async def _load(hass: HomeAssistant) -> dict[str, dict[str, Any]]:
    # without cookies, see WaterCoordinator
    session = async_create_clientsession(hass, auto_cleanup=False, cookie_jar=aiohttp.DummyCookieJar())
    try:
        feed = await fetch_feed(session, dt_util.utcnow())
    finally:
        session.detach()
    infos = sorted((station_info(key, reading) for key, reading in feed.items()), key=sort_key)
    return {i["id"]: i for i in infos}


def _schema(stations: dict[str, dict[str, Any]], chosen: list[str]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_STATIONS, default=chosen): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[selector.SelectOptionDict(value=k, label=station_label(i)) for k, i in stations.items()],
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


class WaterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._stations: dict[str, dict[str, Any]] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self._stations:
            try:
                self._stations = await _load(self.hass)
            except WaterApiError as err:
                _LOGGER.error("Could not load the station list: %s", err)
                return self.async_abort(reason="cannot_connect")
        errors = {}
        if user_input is not None:
            if chosen := user_input[CONF_STATIONS]:
                return self.async_create_entry(
                    title="Vízállás", data={}, options={CONF_STATIONS: [self._stations[k] for k in chosen]}
                )
            errors = {CONF_STATIONS: "no_station"}
        return self.async_show_form(step_id="user", data_schema=_schema(self._stations, []), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return WaterOptionsFlow()


class WaterOptionsFlow(OptionsFlow):
    """Add or remove gauges."""

    def __init__(self) -> None:
        self._stations: dict[str, dict[str, Any]] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        current = {s["id"]: s for s in self.config_entry.options[CONF_STATIONS]}
        if not self._stations:
            try:
                self._stations = current | await _load(self.hass)
            except WaterApiError as err:
                _LOGGER.error("Could not load the station list: %s", err)
                return self.async_abort(reason="cannot_connect")
        errors = {}
        if user_input is not None:
            if chosen := user_input[CONF_STATIONS]:
                return self.async_create_entry(data={CONF_STATIONS: [self._stations[k] for k in chosen]})
            errors = {CONF_STATIONS: "no_station"}
        return self.async_show_form(
            step_id="init", data_schema=_schema(self._stations, list(current)), errors=errors
        )
