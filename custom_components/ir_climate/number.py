"""I Follow interval: minimum seconds between room temperature updates."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import IrClimateConfigEntry
from .const import DOMAIN, MAX_IFOLLOW_INTERVAL, MIN_IFOLLOW_INTERVAL

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IrClimateConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([IFollowInterval(entry)])


class IFollowInterval(NumberEntity, RestoreEntity):
    """A changed sensor value is sent at most once per this many seconds."""

    _attr_has_entity_name = True
    _attr_translation_key = "i_follow_interval"
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = float(MIN_IFOLLOW_INTERVAL)
    _attr_native_max_value = float(MAX_IFOLLOW_INTERVAL)
    _attr_native_step = 10.0
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS

    def __init__(self, entry: IrClimateConfigEntry) -> None:
        self._runtime = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_i_follow_interval"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> float:
        return self._runtime.ifollow_interval

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            try:
                value = float(last.state)
            except ValueError:
                return
            self._runtime.ifollow_interval = max(
                self._attr_native_min_value, min(self._attr_native_max_value, value)
            )

    async def async_set_native_value(self, value: float) -> None:
        self._runtime.ifollow_interval = float(value)
        self.async_write_ha_state()
