"""KELON168 family IR protocol (Kelon, Hisense, Electra, Tadiran, Tornado...).

Pure Python, no Home Assistant imports. Ported from the Jinja generator of
script.bedroom_ac_ir_send, which drove this unit through a Broadlink RM4 mini.

State frame: 21 bytes, each sent LSB first as (mark 18 ticks, space 18 = 0 / 54 = 1),
preceded by a 286/145 tick header. A 255 tick gap separates the byte groups 0-5, 6-13 and
14-20 and the frame ends on a mark. Times are in Broadlink ticks (8192 / 269 us).

Byte layout (see the README in the backup for the full table):
  0, 1   131, 6 fixed
  2      fan: auto 0, low 3, medium 2, high 1 (fan_only + auto = 1)
  3      cool/heat: (temp - 16) * 16 + mode; dry/fan_only: 112 + mode
         mode low bits: heat 0, cool 2, dry 3, fan_only 4
  6      146, or 147 while I Feel is on
  7      lookup by mode and fan
  11     128 while I Feel is on
  12     I Feel sensor temperature in C
  13     per bit parity over bytes 0-12 plus a fixed 133
  15     lookup by mode and fan, 13 while I Feel is on
  18     8
  20     lookup by byte 15

The unit has no absolute power bit in the state frame: switching on sends the fixed
power frame and then the state frame; switching off sends the power frame and then the
fixed off frame.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, replace

TICK_US = 8192 / 269
MODULATION_HZ = 38000

MODES = ("cool", "heat", "dry", "fan_only")
FANS = ("auto", "low", "medium", "high")
MIN_TEMP = 16
MAX_TEMP = 30

_MODE_LOW = {"cool": 2, "heat": 0, "dry": 3, "fan_only": 4}
_FAN_B2 = {"auto": 0, "low": 3, "medium": 2, "high": 1}
_B7 = {
    "cool_auto": 5, "cool_low": 50, "cool_medium": 46, "cool_high": 46,
    "heat_auto": 37, "heat_low": 50, "heat_medium": 46, "heat_high": 46,
    "dry_auto": 40, "dry_low": 40, "dry_medium": 40, "dry_high": 40,
    "fan_only_auto": 42, "fan_only_low": 50, "fan_only_medium": 46, "fan_only_high": 46,
}
_B15 = {
    "cool_auto": 2, "heat_auto": 2,
    "cool_low": 17, "cool_medium": 17, "cool_high": 17,
    "heat_low": 17, "heat_medium": 17, "heat_high": 17,
    "dry_auto": 6, "dry_low": 6, "dry_medium": 6, "dry_high": 6,
    "fan_only_auto": 6, "fan_only_low": 6, "fan_only_medium": 6, "fan_only_high": 6,
}
_B20 = {2: 10, 17: 25, 6: 14, 4: 12, 13: 5, 1: 9}

_MARK = 18
_ONE_SPACE = 54
_GAP = 255
_HEADER = (286, 145)

# Recorded fixed frames (Broadlink packets, base64), decoded to ticks on first use.
_POWER_B64 = "JgBZAQABHpESNhI2EhISEhISEhISEhI2EhISNhI2EhISEhISEhISEhI2EhISEhISEhISEhISEhISEhI2EhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEjYSEhISEjYS/xISEhISNhI2EhISEhISEjYSEhISEhISNhI2EjYSEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISNhI2EjYSEhISEjYSEhISEv8SEhISEhISEhISEhISEhISEhISEhI2EhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEhISEjYSEhISEhISEhISEhISEhISEhISEhISEhISEhISEjYSNhISEhISEhISEg=="
_OFF_B64 = "JgBeAQABHpESNhI2EhMRExISEhMSExI2EhISNhI2EhMRExITERMSExE2EjYSNxETEhISExITEhISEhI2EhMRExI2EjcSNhITEhISEhISEhISExITERMSExETERMSEhISEhMSEhITEhIS/xISEjYSExISEjYSExITEjYSEhI2EjYSExE3EhMRExITEhISEhISEhISExITERMSExETERMSEhISEhMSEhITEhMRExETEhISEhITEhISExISEhISFBATEhISExETEhMSEhISEhISExISEhMRExITEhISNhISEhMRExI2EjcSNxE2EgABABISEhISEhITEhISExISEhMSNhISEhISEhITEhMRExITERMRExISEhISExISEhMSEhISEhMRExISEhMRExITEhISEhITERMSNhISEhMSExISEhISEhISEhMSEhITEhMRExI2EhISEhI2EhMSExETEhISAA0F"


@dataclass(frozen=True)
class AcState:
    mode: str = "cool"
    temp: int = 24
    fan: str = "auto"
    ifeel_temp: int | None = None  # sensor temperature in C, None = I Feel off

    def with_(self, **kw) -> "AcState":
        return replace(self, **kw)


def _decode_packet(b64: str) -> list[int]:
    raw = base64.b64decode(b64)
    length = raw[2] | raw[3] << 8
    body = raw[4 : 4 + length]
    out: list[int] = []
    i = 0
    while i < len(body):
        if body[i] == 0:
            out.append(body[i + 1] << 8 | body[i + 2])
            i += 3
        else:
            out.append(body[i])
            i += 1
    return out


def build_frame(state: AcState) -> bytes:
    """The 21 byte state frame."""
    if state.mode not in _MODE_LOW:
        raise ValueError(f"unknown mode {state.mode}")
    if state.fan not in _FAN_B2:
        raise ValueError(f"unknown fan {state.fan}")
    temp = max(MIN_TEMP, min(MAX_TEMP, int(state.temp)))
    ifeel = state.ifeel_temp is not None
    key = f"{state.mode}_{state.fan}"
    mlo = _MODE_LOW[state.mode]
    if state.mode in ("cool", "heat"):
        b2 = _FAN_B2[state.fan]
        b3 = (temp - 16) * 16 + mlo
    elif state.mode == "fan_only":
        b2 = 1 if state.fan == "auto" else _FAN_B2[state.fan]
        b3 = 112 + mlo
    else:
        b2 = 0
        b3 = 112 + mlo
    b6 = 147 if ifeel else 146
    b11 = 128 if ifeel else 0
    b12 = int(state.ifeel_temp) & 0xFF if ifeel else 0
    b15 = 13 if ifeel else _B15[key]
    b20 = _B20.get(b15, 10)
    head = [131, 6, b2, b3, 0, 0, b6, _B7[key], 0, 0, 0, b11, b12]
    parity = 0
    for bit in range(8):
        ones = sum((v >> bit) & 1 for v in head + [133])
        parity |= (ones & 1) << bit
    return bytes(head + [parity, 0, b15, 0, 0, 8, 0, b20])


def frame_to_ticks(frame: bytes) -> list[int]:
    """Broadlink ticks: pulse, space, pulse, ... ending on a pulse."""
    ticks: list[int] = list(_HEADER)
    groups = ((0, 6), (6, 14), (14, 21))
    for n, (a, b) in enumerate(groups):
        for byte in frame[a:b]:
            for i in range(8):
                ticks += [_MARK, _ONE_SPACE if (byte >> i) & 1 else _MARK]
        ticks.append(_MARK)
        if n < 2:
            ticks.append(_GAP)
    return ticks


def ticks_to_timings(ticks: list[int]) -> list[int]:
    out = []
    for i, t in enumerate(ticks):
        us = int(round(t * TICK_US))
        out.append(us if i % 2 == 0 else -us)
    return out


def build_timings(state: AcState) -> list[int]:
    return ticks_to_timings(frame_to_ticks(build_frame(state)))


def power_timings() -> list[int]:
    return ticks_to_timings(_decode_packet(_POWER_B64))


def off_timings() -> list[int]:
    return ticks_to_timings(_decode_packet(_OFF_B64))
