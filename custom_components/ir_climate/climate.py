"""Climate platform for IR Climate."""
from __future__ import annotations

from dataclasses import replace
import logging
import time
from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.components.infrared import InfraredEmitterConsumerEntity
from homeassistant.const import (
    ATTR_TEMPERATURE,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfTemperature,
)
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.restore_state import RestoreEntity

from . import IrClimateConfigEntry
from .command import IrCommand
from .const import (
    CONF_EMITTER,
    CONF_NAME,
    CONF_SENSOR,
    DEFAULT_NAME,
    DOMAIN,
    CONF_IFOLLOW_INTERVAL,
    DEFAULT_IFOLLOW_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 1

_HA_TO_MODE = {
    HVACMode.COOL: "cool",
    HVACMode.HEAT: "heat",
    HVACMode.DRY: "dry",
    HVACMode.FAN_ONLY: "fan_only",
    HVACMode.AUTO: "auto",
}
_MODE_TO_HA = {v: k for k, v in _HA_TO_MODE.items()}
_HA_FAN = {FAN_AUTO: "auto", FAN_LOW: "low", FAN_MEDIUM: "medium", FAN_HIGH: "high"}
_FAN_HA = {v: k for k, v in _HA_FAN.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IrClimateConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([IrClimate(entry)])


class IrClimate(InfraredEmitterConsumerEntity, ClimateEntity, RestoreEntity):
    """Infrared air conditioner (assumed state), features depend on the model."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_assumed_state = True
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1.0

    def __init__(self, entry: IrClimateConfigEntry) -> None:
        self._runtime = entry.runtime_data
        self._spec = spec = entry.runtime_data.spec
        self._infrared_emitter_entity_id = entry.data[CONF_EMITTER]
        self._sensor_entity_id: str | None = entry.data.get(CONF_SENSOR)
        self._ifollow_timer: CALLBACK_TYPE | None = None
        self._ifollow_interval: float = float(
            entry.options.get(CONF_IFOLLOW_INTERVAL, DEFAULT_IFOLLOW_INTERVAL)
        )
        # sensor value and time of the last frame that carried one
        self._follow_sent: int | None = None
        self._follow_sent_at: float = 0.0
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
            manufacturer=spec.manufacturer,
            model=spec.device_model,
        )
        self._attr_min_temp = float(spec.min_temp)
        self._attr_max_temp = float(spec.max_temp)
        self._attr_hvac_modes = [
            HVACMode.OFF,
            *(_MODE_TO_HA[m] for m in spec.modes),
        ]
        self._attr_fan_modes = [_FAN_HA[f] for f in spec.fans]
        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.FAN_MODE
            | ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
        )
        if len(spec.presets) > 1:
            self._attr_preset_modes = list(spec.presets)
            features |= ClimateEntityFeature.PRESET_MODE
        if spec.swing_v:
            self._attr_swing_modes = list(spec.swing_v)
            features |= ClimateEntityFeature.SWING_MODE
        if spec.swing_h:
            self._attr_swing_horizontal_modes = list(spec.swing_h)
            features |= ClimateEntityFeature.SWING_HORIZONTAL_MODE
        self._attr_supported_features = features
        self._sync_attrs()

    # ---------- state helpers ----------
    def _sync_attrs(self) -> None:
        st = self._runtime.ac_state
        self._attr_hvac_mode = _MODE_TO_HA[st.mode] if st.power else HVACMode.OFF
        self._attr_native_target_temperature = float(st.temp)
        self._attr_fan_mode = _FAN_HA[st.fan]
        if self._spec.swing_v:
            self._attr_swing_mode = st.swing_v
        if self._spec.swing_h:
            self._attr_swing_horizontal_mode = st.swing_h
        if len(self._spec.presets) > 1:
            self._attr_preset_mode = st.preset

    def _follow_value(self) -> int | None:
        """Sensor temperature to put into the frame, or None when I Follow is off."""
        if not self._runtime.ifollow_enabled or not self._sensor_entity_id:
            return None
        state = self.hass.states.get(self._sensor_entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        try:
            return max(0, min(50, round(float(state.state))))
        except ValueError:
            return None

    @property
    def _powered(self) -> bool:
        return self._runtime.ac_state.power

    async def _async_send(self, **changes: Any) -> None:
        """Send the frames for the changed state, then keep the new state."""
        rt = self._runtime
        async with rt.send_lock:
            prev = rt.ac_state
            new = replace(prev, **changes)
            follow = self._follow_value()
            frames = self._spec.build(prev, replace(new, follow_temp=follow))
            for timings in frames:
                await self._send_command(IrCommand(timings, self._spec.modulation))
            rt.ac_state = new
            if frames and follow is not None:
                self._follow_sent = follow
                self._follow_sent_at = time.monotonic()
        self._sync_attrs()
        self.async_write_ha_state()

    async def _async_record(self, **changes: Any) -> None:
        """Remember changes made while the unit is off; the next frame carries them."""
        async with self._runtime.send_lock:
            self._runtime.ac_state = replace(self._runtime.ac_state, **changes)
        self._sync_attrs()
        self.async_write_ha_state()

    async def _async_apply(self, **changes: Any) -> None:
        if self._powered:
            await self._async_send(**changes)
        else:
            await self._async_record(**changes)

    # ---------- lifecycle ----------
    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._runtime.ifollow_changed = self._async_ifollow_changed
        self.async_on_remove(self._clear_ifollow_hooks)

        if (last := await self.async_get_last_state()) is not None and last.state not in (
            STATE_UNAVAILABLE,
            STATE_UNKNOWN,
        ):
            spec = self._spec
            changes: dict[str, Any] = {}
            modes = {_MODE_TO_HA[m].value: m for m in spec.modes}
            if last.state in modes:
                changes["power"] = True
                changes["mode"] = modes[last.state]
            elif last.state == HVACMode.OFF:
                changes["power"] = False
            attrs = last.attributes
            if (t := attrs.get(ATTR_TEMPERATURE)) is not None:
                changes["temp"] = max(spec.min_temp, min(spec.max_temp, round(float(t))))
            if (fm := attrs.get("fan_mode")) in _HA_FAN and _HA_FAN[fm] in spec.fans:
                changes["fan"] = _HA_FAN[fm]
            if (sm := attrs.get("swing_mode")) in spec.swing_v:
                changes["swing_v"] = sm
            if (hm := attrs.get("swing_horizontal_mode")) in spec.swing_h:
                changes["swing_h"] = hm
            if (pm := attrs.get("preset_mode")) in spec.presets:
                changes["preset"] = pm
            self._runtime.ac_state = replace(self._runtime.ac_state, **changes)
            self._sync_attrs()

        if self._sensor_entity_id:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self._sensor_entity_id], self._async_sensor_changed
                )
            )

    @callback
    def _clear_ifollow_hooks(self) -> None:
        self._runtime.ifollow_changed = None
        if self._ifollow_timer is not None:
            self._ifollow_timer()
            self._ifollow_timer = None

    # ---------- I Follow ----------
    @callback
    def _async_sensor_changed(self, event: Event[EventStateChangedData]) -> None:
        """Send a changed sensor value, at most once per interval."""
        if not (self._runtime.ifollow_enabled and self._powered):
            return
        if self._ifollow_timer is not None:
            return  # a resend is already scheduled and will use the latest value
        value = self._follow_value()
        if value is None or value == self._follow_sent:
            return

        async def _resend(_now: Any) -> None:
            self._ifollow_timer = None
            if self._runtime.ifollow_enabled and self._powered:
                await self._async_send()

        wait = self._ifollow_interval - (time.monotonic() - self._follow_sent_at)
        self._ifollow_timer = async_call_later(self.hass, max(0.0, wait), _resend)

    async def _async_ifollow_changed(self) -> None:
        """Called by the I Follow switch: resend now so the unit sees the change."""
        if self._powered:
            await self._async_send()

    # ---------- climate services ----------
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode is HVACMode.OFF:
            await self._async_send(power=False)
        else:
            await self._async_send(power=True, mode=_HA_TO_MODE[hvac_mode])

    async def async_turn_on(self) -> None:
        await self._async_send(power=True)

    async def async_turn_off(self) -> None:
        await self._async_send(power=False)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temp = round(kwargs[ATTR_TEMPERATURE])
        hvac_mode: HVACMode | None = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode is HVACMode.OFF:
            await self._async_send(temp=temp, power=False)
        elif hvac_mode is not None:
            await self._async_send(temp=temp, power=True, mode=_HA_TO_MODE[hvac_mode])
        else:
            await self._async_apply(temp=temp)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        await self._async_apply(fan=_HA_FAN[fan_mode])

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        await self._async_apply(swing_v=swing_mode)

    async def async_set_swing_horizontal_mode(self, swing_horizontal_mode: str) -> None:
        await self._async_apply(swing_h=swing_horizontal_mode)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        await self._async_apply(preset=preset_mode)
