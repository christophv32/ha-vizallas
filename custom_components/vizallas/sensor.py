"""Water level."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import WaterCoordinator
from .entity import WaterEntity
from .model import GRADE_TEXT


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: WaterCoordinator = entry.runtime_data
    async_add_entities(LevelSensor(coordinator, sid, "level") for sid in coordinator.stations)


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
            "elozmeny": r["elozmeny"],
        }
