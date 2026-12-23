"""Water level, temperature and discharge."""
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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: WaterCoordinator = entry.runtime_data
    entities: list[SensorEntity] = []
    for sid in coordinator.stations:
        entities.append(LevelSensor(coordinator, sid, "level"))
        reading = coordinator.data.get(sid) or {}
        # not every gauge measures these
        if reading.get("homerseklet") is not None:
            entities.append(TemperatureSensor(coordinator, sid, "temperature"))
        if reading.get("vizhozam") is not None:
            entities.append(DischargeSensor(coordinator, sid, "discharge"))
    async_add_entities(entities)


class LevelSensor(WaterEntity, SensorEntity):
    """Level in cm above the zero point of the gauge (it can be negative)."""

    _attr_native_unit_of_measurement = UnitOfLength.CENTIMETERS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _unrecorded_attributes = frozenset({"elozmeny", "fokok", "lkv", "lnv", "latitude", "longitude"})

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
            "homerseklet": r.get("homerseklet"),
            "vizhozam": r.get("vizhozam"),
            "mert": r["mert"],
            "elozmeny": r["elozmeny"],
        }


class TemperatureSensor(WaterEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        return self.reading.get("homerseklet")


class DischargeSensor(WaterEntity, SensorEntity):
    _attr_native_unit_of_measurement = "m³/s"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        return self.reading.get("vizhozam")
