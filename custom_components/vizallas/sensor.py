"""Water level."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import WaterCoordinator
from .entity import WaterEntity
from .model import GRADE_TEXT
from .temperature import TEMP_ATTRIBUTION, TEMP_PLACE, has_temperature


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: WaterCoordinator = entry.runtime_data
    async_add_entities(LevelSensor(coordinator, sid, "level") for sid in coordinator.stations)
    async_add_entities(
        TemperatureSensor(coordinator, sid, "temperature")
        for sid, info in coordinator.stations.items() if has_temperature(info)
    )


class LevelSensor(WaterEntity, SensorEntity):
    """Level in cm above the zero point of the gauge (it can be negative)."""

    _attr_native_unit_of_measurement = UnitOfLength.CENTIMETERS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _unrecorded_attributes = frozenset({"elozmeny", "fokok", "lkv", "lnv"})

    @property
    def native_value(self) -> float | None:
        return self.reading.get("szint")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r, info = self.reading, self.info
        if not r:
            return {}
        return {
            "allomas": info["nev"],
            "viz": info["viz"],
            "valtozas_24h": r["valtozas_24h"],
            "irany": r["irany"],
            "fokozat": r["fokozat"],
            "fokozat_szoveg": GRADE_TEXT[r["fokozat"]],
            "kovetkezo_fok": r["kovetkezo_fok"],
            "fokok": info["fokok"],
            "lkv": info["lkv"],
            "lnv": info["lnv"],
            "mert": r["mert"],
            **(r["ertekeles"] or {}),
            "elozmeny": r["elozmeny"],
        }


class TemperatureSensor(WaterEntity, SensorEntity):
    """Water temperature of Lake Balaton, measured at Siófok."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_attribution = TEMP_ATTRIBUTION

    @property
    def reading(self) -> dict[str, Any]:
        return self.coordinator.temperature or {}

    @property
    def native_value(self) -> float | None:
        return self.reading.get("ho")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not (r := self.reading):
            return {}
        return {
            "meroallomas": TEMP_PLACE,
            **{k: v for k, v in r.items() if k != "ho"},
        }
