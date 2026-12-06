"""Coolix IR protocol (Elco ELCO 15 / WMD12FXN, remote S08N3 and other Coolix units).

Pure Python, no Home Assistant imports. Reverse engineered from 13 captures of the original
remote through a Broadlink RM4 mini.

A message is 48 bits, MSB first, sent twice. Every data byte is followed by its inverse, so
there are 3 data bytes and 3 inverted bytes:

  B2 4D  fan ~fan  tempmode ~tempmode

Times are Broadlink ticks (8192 / 269 us): header mark 140, space 141, then per bit a mark of 17
and a space of 17 (zero) or 52 (one), a final mark of 17, a gap of 166 and the same message again.

  fan byte      (fan << 5) | sensor, fan auto 5, low 4, medium 2, high 1.
                sensor is the low 5 bits: 0x1F means "no sensor value", otherwise the room
                temperature for I Feel (taken from the open source Coolix layout, not verified
                on the unit). Dry and auto modes use fan bits 0 and no sensor (0x1F).
  tempmode      (temp code << 4) | mode: cool 0, dry 4, auto 8, heat 0xC.
                Fan only is mode 4 with temp code 0xE.
  temp codes    17 0, 18 1, 19 3, 20 2, 21 6, 22 7, 23 5, 24 4, 25 C, 26 D, 27 9, 28 8, 29 A, 30 B

Fixed commands: power off 7B 84 E0 1F, swing toggle 6B 94 E0 1F (same B2 4D prefix). There is no
power on command: any state message turns the unit on.
"""
from __future__ import annotations

from dataclasses import dataclass

TICK_US = 8192 / 269
MODULATION_HZ = 38000

MODES = ("cool", "heat", "dry", "fan_only", "auto")
FANS = ("auto", "low", "medium", "high")
MIN_TEMP = 17
MAX_TEMP = 30

_MODE_NIBBLE = {"cool": 0x0, "dry": 0x4, "auto": 0x8, "heat": 0xC, "fan_only": 0x4}
_TEMP_CODE = {
    17: 0x0, 18: 0x1, 19: 0x3, 20: 0x2, 21: 0x6, 22: 0x7, 23: 0x5,
    24: 0x4, 25: 0xC, 26: 0xD, 27: 0x9, 28: 0x8, 29: 0xA, 30: 0xB,
}
_FAN_BITS = {"auto": 5, "low": 4, "medium": 2, "high": 1}
_NO_SENSOR = 0x1F
_FAN_ONLY_CODE = 0xE

_HEADER = (140, 141)
_MARK = 17
_ZERO = 17
_ONE = 52
_GAP = 166

OFF_FRAME = bytes.fromhex("B24D7B84E01F")
SWING_FRAME = bytes.fromhex("B24D6B94E01F")


@dataclass(frozen=True)
class AcState:
    mode: str = "cool"
    temp: int = 24
    fan: str = "auto"
    sensor_temp: int | None = None  # I Feel room temperature in C, None = off


_ZONE_FOLLOW_HEAD = 0x08  # first byte 0xBA instead of 0xB2
_ZONE_FOLLOW_TAIL = 0x02  # bit 1 of the mode/temperature byte


def _with_inverse(*values: int, zone_follow: bool = False) -> bytes:
    head = 0xB2 | (_ZONE_FOLLOW_HEAD if zone_follow else 0)
    out = bytearray([head, ~head & 0xFF])
    for v in values:
        out += bytes([v & 0xFF, ~v & 0xFF])
    return bytes(out)


def build_frame(state: AcState) -> bytes:
    """The 6 byte state message."""
    if state.mode not in _MODE_NIBBLE:
        raise ValueError(f"unknown mode {state.mode}")
    if state.fan not in _FAN_BITS:
        raise ValueError(f"unknown fan {state.fan}")
    sensor = _NO_SENSOR
    if state.sensor_temp is not None:
        sensor = max(0, min(30, int(state.sensor_temp)))
    if state.mode in ("dry", "auto"):
        fan_byte = sensor  # fan is automatic and fixed in these modes
    else:
        fan_byte = (_FAN_BITS[state.fan] << 5) | sensor
    if state.mode == "fan_only":
        code = _FAN_ONLY_CODE
    else:
        code = _TEMP_CODE[max(MIN_TEMP, min(MAX_TEMP, int(state.temp)))]
    # a frame that carries a room temperature also sets the zone follow bits, as the remote's own
    # I Feel frames do (captured from the Elco remote); without them the unit may ignore the value
    follow = state.sensor_temp is not None
    tail = (code << 4) | _MODE_NIBBLE[state.mode] | (_ZONE_FOLLOW_TAIL if follow else 0)
    return _with_inverse(fan_byte, tail, zone_follow=follow)


def decode_frame(frame: bytes) -> dict:
    """Inverse of build_frame, for tests and diagnostics."""
    if len(frame) != 6 or frame[0] not in (0xB2, 0xBA) or frame[1] != ~frame[0] & 0xFF:
        raise ValueError("not a Coolix frame")
    follow = frame[0] == 0xBA
    if frame[2] != ~frame[3] & 0xFF or frame[4] != ~frame[5] & 0xFF:
        raise ValueError("inverse bytes do not match")
    fan_byte, tm = frame[2], frame[4]
    if frame in (OFF_FRAME, SWING_FRAME):
        return {"command": "off" if frame == OFF_FRAME else "swing"}
    code, nib = tm >> 4, tm & 0xC
    sensor = fan_byte & 0x1F
    fan_bits = fan_byte >> 5
    if code == _FAN_ONLY_CODE and nib == 4:
        mode = "fan_only"
    else:
        mode = {0: "cool", 4: "dry", 8: "auto", 0xC: "heat"}[nib]
    fan = {v: k for k, v in _FAN_BITS.items()}.get(fan_bits)
    temp = {v: k for k, v in _TEMP_CODE.items()}.get(code)
    return {
        "mode": mode,
        "temp": None if mode == "fan_only" else temp,
        "fan": None if mode in ("dry", "auto") else fan,
        "sensor": None if sensor == _NO_SENSOR else sensor,
        "zone_follow": follow,
    }


def frame_to_ticks(frame: bytes) -> list[int]:
    """Broadlink ticks: mark, space, ... ending on a mark. The message is sent twice."""
    ticks: list[int] = []
    for rep in range(2):
        ticks += list(_HEADER)
        for byte in frame:
            for i in range(7, -1, -1):
                ticks += [_MARK, _ONE if (byte >> i) & 1 else _ZERO]
        ticks.append(_MARK)
        if rep == 0:
            ticks.append(_GAP)
    return ticks


def ticks_to_timings(ticks: list[int]) -> list[int]:
    return [
        int(round(t * TICK_US)) * (1 if i % 2 == 0 else -1) for i, t in enumerate(ticks)
    ]


def build_timings(state: AcState) -> list[int]:
    return ticks_to_timings(frame_to_ticks(build_frame(state)))


def off_timings() -> list[int]:
    return ticks_to_timings(frame_to_ticks(OFF_FRAME))


def swing_timings() -> list[int]:
    return ticks_to_timings(frame_to_ticks(SWING_FRAME))
