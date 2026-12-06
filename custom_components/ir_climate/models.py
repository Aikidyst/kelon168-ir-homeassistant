"""Supported air conditioner models and the state the entities share.

A model knows which features the unit has and how to turn a change of state into the
IR frames it needs. Everything else (config flow, climate entity, I Follow) is common.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from . import coolix, electra, kelon168, kelon168_hisense as hisense, protocol


@dataclass(frozen=True)
class UnitState:
    """What the integration believes the unit is set to (assumed state)."""

    power: bool = False
    mode: str = "cool"  # cool | heat | dry | fan_only | auto
    temp: int = 24
    fan: str = "auto"  # auto | low | medium | high
    preset: str = "none"  # none | turbo | quiet
    swing_v: str = "mid"
    swing_h: str = "center"
    follow_temp: int | None = None  # I Follow / I Feel sensor value, None = off


Frames = list[list[int]]  # one signed-microsecond timing list per IR frame to send


@dataclass(frozen=True)
class ModelSpec:
    key: str
    name: str
    manufacturer: str
    device_model: str
    modes: tuple[str, ...]
    fans: tuple[str, ...]
    presets: tuple[str, ...]
    swing_v: tuple[str, ...]
    swing_h: tuple[str, ...]
    min_temp: int
    max_temp: int
    modulation: int
    build: Callable[[UnitState, UnitState], Frames]
    frame_delay: float = 0.0  # seconds to wait between the frames of one change


def _build_air_one(prev: UnitState, new: UnitState) -> Frames:
    return [
        protocol.build_timings(
            protocol.AcState(
                mode=new.mode,
                temp=new.temp,
                fan=new.fan,
                power=new.power,
                function=new.preset,
                swing_v=protocol.VSWING[new.swing_v],
                swing_h=protocol.HSWING[new.swing_h],
                ifollow_temp=new.follow_temp,
            )
        )
    ]


def _build_kelon168(prev: UnitState, new: UnitState) -> Frames:
    state = kelon168.AcState(
        mode=new.mode, temp=new.temp, fan=new.fan, ifeel_temp=new.follow_temp
    )
    if new.power and not prev.power:
        return [kelon168.power_timings(), kelon168.build_timings(state)]
    if not new.power:
        return [kelon168.power_timings(), kelon168.off_timings()] if prev.power else []
    return [kelon168.build_timings(state)]


def _build_coolix(prev: UnitState, new: UnitState) -> Frames:
    if not new.power:
        return [coolix.off_timings()] if prev.power else []
    state = coolix.AcState(
        mode=new.mode, temp=new.temp, fan=new.fan, sensor_temp=new.follow_temp
    )
    return [coolix.build_timings(state)]


def _build_electra(prev: UnitState, new: UnitState) -> Frames:
    if not new.power and not prev.power:
        return []
    state = electra.AcState(
        mode=new.mode, temp=new.temp, fan=new.fan, power=new.power,
        sensor_temp=new.follow_temp,
    )
    return [electra.build_timings(state)]


def _build_hisense(prev: UnitState, new: UnitState) -> Frames:
    if new.power and not prev.power:
        return [
            hisense.turbo_timings(),
            hisense.frame_timings(hisense.state_after_turbo(new.mode, new.temp, new.fan)),
        ]
    if not new.power:
        if not prev.power:
            return []
        return [
            hisense.turbo_timings(),
            hisense.frame_timings(
                hisense.button_frame("fan_only", prev.temp, prev.fan, powered=True, command="mode")
            ),
            hisense.frame_timings(
                hisense.button_frame("fan_only", prev.temp, prev.fan, powered=False, command="power")
            ),
        ]
    if new.mode != prev.mode:
        command = "mode"
    elif new.temp != prev.temp:
        command = "temperature"
    elif new.fan != prev.fan:
        command = "fan"
    else:
        return []  # nothing the unit would see (this variant has no I Feel)
    return [
        hisense.frame_timings(
            hisense.button_frame(new.mode, new.temp, new.fan, powered=True, command=command)
        )
    ]


AIR_ONE_INV = ModelSpec(
    key="air_one_inv",
    name="Haier AC176 family (Tadiran Air One INV)",
    manufacturer="Tadiran",
    device_model="Air One INV 180",
    modes=("cool", "heat", "dry", "fan_only", "auto"),
    fans=protocol.FANS,
    presets=("none", "turbo", "quiet"),
    swing_v=tuple(protocol.VSWING),
    swing_h=tuple(protocol.HSWING),
    min_temp=protocol.MIN_TEMP,
    max_temp=protocol.MAX_TEMP,
    modulation=protocol.MODULATION_HZ,
    build=_build_air_one,
)

KELON168 = ModelSpec(
    key="kelon168",
    name="Kelon168 family (Kelon, Hisense, Electra, Tadiran, Tornado)",
    manufacturer="Tornado",
    device_model="MASTER-17A PLUS (AS-12HR4SUATD)",
    modes=kelon168.MODES,
    fans=kelon168.FANS,
    presets=("none",),
    swing_v=(),
    swing_h=(),
    min_temp=kelon168.MIN_TEMP,
    max_temp=kelon168.MAX_TEMP,
    modulation=kelon168.MODULATION_HZ,
    build=_build_kelon168,
)

KELON168_HISENSE = ModelSpec(
    key="kelon168_hisense",
    name="Kelon168, Hisense variant (AST-09UW4RVETG00A, remote DG11R2-01) - untested",
    manufacturer="Hisense",
    device_model="AST-09UW4RVETG00A (untested)",
    modes=hisense.MODES,
    fans=hisense.FANS,
    presets=("none",),
    swing_v=(),
    swing_h=(),
    min_temp=hisense.MIN_TEMP,
    max_temp=hisense.MAX_TEMP,
    modulation=hisense.MODULATION_HZ,
    build=_build_hisense,
    frame_delay=hisense.FRAME_DELAY,
)

ELCO_COOLIX = ModelSpec(
    key="coolix",
    name="Coolix family (Elco ELCO 15)",
    manufacturer="Elco",
    device_model="ELCO 15 / WMD12FXN",
    modes=coolix.MODES,
    fans=coolix.FANS,
    presets=("none",),
    swing_v=(),
    swing_h=(),
    min_temp=coolix.MIN_TEMP,
    max_temp=coolix.MAX_TEMP,
    modulation=coolix.MODULATION_HZ,
    build=_build_coolix,
)

ELECTRA = ModelSpec(
    key="electra",
    name="Electra protocol (Electra Classic INV, AEG, AUX, Centek, Electrolux) - untested",
    manufacturer="Electra",
    device_model="Electra protocol (untested)",
    modes=electra.MODES,
    fans=electra.FANS,
    presets=("none",),
    swing_v=(),
    swing_h=(),
    min_temp=electra.MIN_TEMP,
    max_temp=electra.MAX_TEMP,
    modulation=electra.MODULATION_HZ,
    build=_build_electra,
)

MODELS: dict[str, ModelSpec] = {
    m.key: m for m in (AIR_ONE_INV, KELON168, KELON168_HISENSE, ELCO_COOLIX, ELECTRA)
}
DEFAULT_MODEL = AIR_ONE_INV.key
