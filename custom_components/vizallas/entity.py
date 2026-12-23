"""Common parts of the entities."""
from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN
from .coordinator import WaterCoordinator
from .model import station_label


class WaterEntity(CoordinatorEntity[WaterCoordinator]):
    """One value of one gauge."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: WaterCoordinator, sid: int, key: str) -> None:
        super().__init__(coordinator)
        self.sid = sid
        self.info = coordinator.stations[sid]
        self._attr_unique_id = f"{sid}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(sid))},
            name=station_label({**self.info, "fkm": None}),
            manufacturer="Országos Vízügyi Főigazgatóság",
            model="Vízmérce",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://data.vizugy.hu",
        )

    @property
    def reading(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self.sid) or {}

    @property
    def available(self) -> bool:
        return super().available and bool(self.reading)
