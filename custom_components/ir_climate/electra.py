"""Electra AC IR protocol (Electra Classic INV 17 / AXW12DCS, AEG, AUX, Centek, Electrolux...).

UNTESTED: built from the layout in the IRremoteESP8266 library (ir_Electra.h / ir_Electra.cpp),
no capture or hardware test exists for it in this project. Pure Python, no Home Assistant imports.

State: 13 bytes, each sent LSB first. Bit fields are listed from the least significant bit up:

  0   0xC3 fixed
  1   bits 0-2 vertical swing (0 on, 7 off), bits 3-7 temperature - 8
  2   bits 5-7 horizontal swing (0 on, 7 off)
  3   bit 6 sensor update
  4   bits 5-7 fan: auto 5, low 3, medium 2, high 1
  5   bit 6 turbo, bit 7 quiet
  6   bit 3 I Feel, bits 5-7 mode: auto 0, cool 1, dry 2, heat 4, fan only 6
  7   I Feel sensor temperature + 0x4A (0 when I Feel is off)
  9   bit 2 clean, bit 5 power
  11  light toggle, 0x08 for "off" (the library default)
  12  sum of bytes 0-11

Timings in microseconds: header 9166 / 4470, bit mark 646, one space 1647, zero space 547,
then a final bit mark. The message is sent once.

Open questions, to be settled on a real unit: whether the power bit is absolute or a toggle,
and the swing bits in a plain state frame. This module sends power as an absolute bit and
swing off.
"""
from __future__ import annotations

from dataclasses import dataclass

MODULATION_HZ = 38000

MODES = ("cool", "heat", "dry", "fan_only", "auto")
FANS = ("auto", "low", "medium", "high")
MIN_TEMP = 16
MAX_TEMP = 32

_MODE = {"auto": 0, "cool": 1, "dry": 2, "heat": 4, "fan_only": 6}
_FAN = {"auto": 5, "low": 3, "medium": 2, "high": 1}
_TEMP_DELTA = 8
_SENSOR_DELTA = 0x4A
_SWING_OFF = 7
_LIGHT_OFF = 0x08

_HDR_MARK, _HDR_SPACE = 9166, 4470
_BIT_MARK, _ONE_SPACE, _ZERO_SPACE = 646, 1647, 547


@dataclass(frozen=True)
class AcState:
    mode: str = "cool"
    temp: int = 24
    fan: str = "auto"
    power: bool = True
    sensor_temp: int | None = None  # I Feel room temperature in C, None = off


def build_frame(state: AcState) -> bytes:
    if state.mode not in _MODE:
        raise ValueError(f"unknown mode {state.mode}")
    if state.fan not in _FAN:
        raise ValueError(f"unknown fan {state.fan}")
    temp = max(MIN_TEMP, min(MAX_TEMP, int(state.temp)))
    b = bytearray(13)
    b[0] = 0xC3
    b[1] = _SWING_OFF | ((temp - _TEMP_DELTA) << 3)
    b[2] = _SWING_OFF << 5
    b[4] = _FAN[state.fan] << 5
    ifeel = state.sensor_temp is not None
    b[6] = (_MODE[state.mode] << 5) | (0x08 if ifeel else 0)
    if ifeel:
        b[7] = (max(0, min(50, int(state.sensor_temp))) + _SENSOR_DELTA) & 0xFF
    b[9] = 0x20 if state.power else 0
    b[11] = _LIGHT_OFF
    b[12] = sum(b[:12]) & 0xFF
    return bytes(b)


def decode_frame(frame: bytes) -> dict:
    if len(frame) != 13 or frame[0] != 0xC3 or frame[12] != sum(frame[:12]) & 0xFF:
        raise ValueError("not an Electra frame")
    mode = {v: k for k, v in _MODE.items()}[frame[6] >> 5]
    fan = {v: k for k, v in _FAN.items()}[frame[4] >> 5]
    ifeel = bool(frame[6] & 0x08)
    return {
        "mode": mode,
        "temp": (frame[1] >> 3) + _TEMP_DELTA,
        "fan": fan,
        "power": bool(frame[9] & 0x20),
        "sensor": frame[7] - _SENSOR_DELTA if ifeel else None,
    }


def frame_to_timings(frame: bytes) -> list[int]:
    out = [_HDR_MARK, -_HDR_SPACE]
    for byte in frame:
        for i in range(8):  # LSB first
            out += [_BIT_MARK, -(_ONE_SPACE if (byte >> i) & 1 else _ZERO_SPACE)]
    out.append(_BIT_MARK)
    return out


def build_timings(state: AcState) -> list[int]:
    return frame_to_timings(build_frame(state))
