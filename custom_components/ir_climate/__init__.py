"""Air conditioners controlled through a Home Assistant infrared emitter."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_IFOLLOW_INTERVAL, CONF_MODEL, CONF_SENSOR, DEFAULT_IFOLLOW_INTERVAL
from .models import DEFAULT_MODEL, MODELS, ModelSpec, UnitState

PLATFORMS = [Platform.CLIMATE, Platform.SWITCH, Platform.NUMBER]


@dataclass
class IrClimateRuntimeData:
    """Latest known state of the unit, shared by every entity of the entry.

    Every frame carries the whole state, so a frame that changes one field has to
    resend all the others as the unit last had them.
    """

    spec: ModelSpec
    ac_state: UnitState = field(default_factory=UnitState)
    ifollow_enabled: bool = False
    # minimum seconds between sensor updates; changed live by the interval number entity
    ifollow_interval: float = float(DEFAULT_IFOLLOW_INTERVAL)
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    # set by the climate entity; the switch calls it after toggling I Follow
    ifollow_changed: Callable[[], Awaitable[None]] | None = None


type IrClimateConfigEntry = ConfigEntry[IrClimateRuntimeData]


def _platforms(entry: IrClimateConfigEntry) -> list[Platform]:
    platforms = list(PLATFORMS)
    if not entry.data.get(CONF_SENSOR):
        platforms.remove(Platform.SWITCH)
        platforms.remove(Platform.NUMBER)
    return platforms


async def async_setup_entry(hass: HomeAssistant, entry: IrClimateConfigEntry) -> bool:
    """Set up from a config entry."""
    # Entries made before several models existed have no model: they are the Air One INV.
    spec = MODELS[entry.data.get(CONF_MODEL, DEFAULT_MODEL)]
    entry.runtime_data = IrClimateRuntimeData(
        spec=spec,
        ifollow_interval=float(
            entry.options.get(CONF_IFOLLOW_INTERVAL, DEFAULT_IFOLLOW_INTERVAL)
        ),
    )
    await hass.config_entries.async_forward_entry_setups(entry, _platforms(entry))
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: IrClimateConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: IrClimateConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, _platforms(entry))
