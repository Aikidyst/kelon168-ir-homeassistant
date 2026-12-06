"""I Follow switch: send the room sensor temperature to the unit."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import IrClimateConfigEntry
from .const import DOMAIN

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IrClimateConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([IFollowSwitch(entry)])


class IFollowSwitch(SwitchEntity, RestoreEntity):
    """While on, every frame carries the configured sensor's temperature."""

    _attr_has_entity_name = True
    _attr_translation_key = "i_follow"
    _attr_should_poll = False
    _attr_assumed_state = True

    def __init__(self, entry: IrClimateConfigEntry) -> None:
        self._runtime = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_i_follow"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool:
        return self._runtime.ifollow_enabled

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._runtime.ifollow_enabled = last.state == STATE_ON

    async def _async_set(self, value: bool) -> None:
        self._runtime.ifollow_enabled = value
        self.async_write_ha_state()
        if self._runtime.ifollow_changed is not None:
            await self._runtime.ifollow_changed()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set(False)
