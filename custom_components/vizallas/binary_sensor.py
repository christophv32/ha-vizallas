"""On while the level is at or above the first flood alert level."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import WaterEntity
from .model import GRADE_TEXT


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        FloodSensor(coordinator, sid, "flood")
        for sid, info in coordinator.stations.items()
        if any(limit is not None for limit in info["fokok"])  # the lakes have none
    )


class FloodSensor(WaterEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    @property
    def is_on(self) -> bool:
        return self.reading.get("fokozat", 0) > 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        current = self.reading.get("fokozat", 0)
        return {"fokozat": current, "fokozat_szoveg": GRADE_TEXT[current]}
