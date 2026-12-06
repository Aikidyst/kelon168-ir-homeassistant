"""Tadiran Air One INV (Haier AC176 family) IR protocol.

Pure Python, no Home Assistant imports, so it can be tested on its own.

Frame: 22 bytes, sent MSB first. Layout (reverse engineered from the original remote):

  0   0x59 model "B"
  1   high nibble = temperature - 16, low nibble = vertical swing position
  2   bits 7-5 = horizontal swing, low 5 bits fixed 0x0C
  3   0
  4   bit 6 = power, low 6 bits = clock (the unit ignores it)
  5   fan code << 5            (auto 5, low 3, medium 2, high 1)
  6   0x40 turbo, 0x80 quiet, else 0
  7   mode: cool 0x20, dry 0x40, heat 0x80, fan_only 0xC0, auto 0x00
  8   0
  9   I Follow sensor temperature + 10 (0 when off); 0x80 in auto mode
  10-11 0
  12  button flag (the unit ignores it)
  13  sum of bytes 0-12
  14  0xB7
  15  0
  16  fan mirror (low 0xC0, medium 0x80, high 0x40, auto 0), +2 while I Follow is on
  17-20 0
  21  sum of bytes 14-20

Timings are not computed from scratch: the unit is timing sensitive, so they come from a
recorded template (the original remote's cool 25 frame) in Broadlink ticks, and only the
spaces of bits that differ from the template are replaced (zero = 19 ticks, one = 53).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

# One Broadlink tick in microseconds (8192 / 269).
TICK_US = 8192 / 269
MODULATION_HZ = 38000

MODES = ("cool", "heat", "dry", "fan_only", "auto")
FANS = ("auto", "low", "medium", "high")
FUNCTIONS = ("none", "turbo", "quiet")

MIN_TEMP = 16
MAX_TEMP = 30

_FAN_CODE = {"auto": 5, "low": 3, "medium": 2, "high": 1}
_CODE_FAN = {v: k for k, v in _FAN_CODE.items()}
_MODE_BYTE = {"cool": 0x20, "dry": 0x40, "heat": 0x80, "fan_only": 0xC0, "auto": 0x00}
_BYTE_MODE = {v: k for k, v in _MODE_BYTE.items()}
# Vertical swing nibble the remote showed for each mode in the verified captures.
_DEFAULT_VSWING = {"cool": 0x6, "heat": 0x6, "dry": 0x6, "fan_only": 0x6, "auto": 0xA}

# Vertical swing nibble values (byte 1, low nibble).
VSWING = {
    "auto": 0xC,
    "low": 0xA,
    "low_mid": 0x8,
    "mid": 0x6,
    "upper_mid": 0x4,
    "up": 0x2,
    "airflow_top": 0x1,
    "airflow_low": 0x3,
}
# Horizontal swing value (byte 2, bits 7-5).
HSWING = {
    "center": 0,
    "left_max": 3,
    "left": 4,
    "right": 5,
    "right_max": 6,
    "auto": 7,
}

# cool 25 auto frame of the original remote, in Broadlink ticks:
# 4 header ticks, 176 x (mark, space), 1 final mark.
_TEMPLATE_TICKS = (
    96, 98, 97, 142, 17, 19, 17, 54, 17, 19, 17, 54, 17, 53, 18, 19, 17, 19, 17, 54, 17,
    53, 18, 19, 17, 19, 17, 53, 17, 19, 17, 54, 17, 53, 18, 19, 17, 53, 18, 19, 17, 19,
    18, 18, 18, 53, 18, 53, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18,
    18, 18, 19, 17, 19, 18, 18, 18, 53, 18, 18, 18, 18, 18, 53, 18, 18, 18, 53, 18, 53,
    18, 53, 17, 19, 18, 53, 17, 19, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 18, 18,
    19, 17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 53, 18, 18, 18, 18,
    18, 19, 17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 19, 17,
    18, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19,
    17, 19, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18,
    18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 19,
    17, 53, 18, 53, 18, 18, 18, 19, 17, 19, 17, 19, 18, 53, 17, 54, 17, 53, 18, 53, 18,
    18, 18, 53, 18, 53, 18, 18, 18, 53, 18, 53, 17, 54, 17, 19, 17, 19, 18, 18, 18, 19,
    17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 19, 16, 19, 17,
    19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18,
    18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18,
    19, 17, 19, 17, 19, 18, 18, 18, 18, 18, 19, 17, 19, 17, 19, 18, 18, 18, 19, 17, 19,
    17, 19, 18, 18, 18, 53, 18, 18, 18, 53, 18, 53, 17, 19, 18, 53, 17, 54, 17, 53, 18
)
_TEMPLATE_FRAME = bytes(
    [89, 150, 140, 0, 75, 160, 0, 32, 0, 0, 0, 0, 1, 135, 183, 0, 0, 0, 0, 0, 0, 183]
)
_ZERO_TICKS = 19
_ONE_TICKS = 53


@dataclass(frozen=True)
class AcState:
    """Everything the remote sends in one frame."""

    mode: str = "cool"
    temp: int = 24
    fan: str = "auto"
    power: bool = True
    function: str = "none"  # none | turbo | quiet
    swing_v: int | None = None  # vertical nibble, None = default for the mode
    swing_h: int = 0  # 0..7, see HSWING
    ifollow_temp: int | None = None  # sensor temperature in C, None = I Follow off

    def with_(self, **kw) -> "AcState":
        return replace(self, **kw)


def _clamp_temp(state: AcState) -> int:
    if state.mode == "auto":
        return 26
    if state.mode in ("dry", "fan_only"):
        return 24
    return max(MIN_TEMP, min(MAX_TEMP, int(state.temp)))


def build_frame(state: AcState) -> bytes:
    """Return the 22 byte frame for a state."""
    if state.mode not in _MODE_BYTE:
        raise ValueError(f"unknown mode {state.mode}")
    if state.fan not in _FAN_CODE:
        raise ValueError(f"unknown fan {state.fan}")
    if state.function not in FUNCTIONS:
        raise ValueError(f"unknown function {state.function}")
    if not 0 <= state.swing_h <= 7:
        raise ValueError("swing_h must be 0..7")
    fan_code = 5 if state.mode == "dry" else _FAN_CODE[state.fan]
    vs = _DEFAULT_VSWING[state.mode] if state.swing_v is None else state.swing_v & 0xF
    special = state.function in ("turbo", "quiet")
    b = [0] * 22
    b[0] = 0x59
    b[1] = ((_clamp_temp(state) - 16) << 4) | vs
    b[2] = (state.swing_h << 5) | 0x0C
    b[4] = (0x40 if state.power else 0) | 11
    b[5] = fan_code << 5
    b[6] = 0x40 if state.function == "turbo" else 0x80 if state.function == "quiet" else 0
    b[7] = _MODE_BYTE[state.mode]
    b[9] = 0x80 if state.mode == "auto" else 0
    b[12] = 8 if special else 1
    b[14] = 0xB7
    b[16] = 0 if fan_code == 5 else (fan_code * 64) & 0xFF
    if state.ifollow_temp is not None:
        b[9] = (int(state.ifollow_temp) + 10) & 0xFF
        b[16] = (b[16] + 2) & 0xFF
    b[13] = sum(b[:13]) & 0xFF
    b[21] = sum(b[14:21]) & 0xFF
    return bytes(b)


def parse_frame(frame: bytes) -> AcState:
    """Inverse of build_frame (used by tests and for decoding captures)."""
    if len(frame) != 22 or frame[0] != 0x59:
        raise ValueError("not an Air One frame")
    mode = _BYTE_MODE[frame[7]]
    ifollow = None
    if 0 < frame[9] < 0x80:
        ifollow = frame[9] - 10
    function = "turbo" if frame[6] == 0x40 else "quiet" if frame[6] == 0x80 else "none"
    return AcState(
        mode=mode,
        temp=(frame[1] >> 4) + 16,
        fan=_CODE_FAN[frame[5] >> 5],
        power=bool(frame[4] & 0x40),
        function=function,
        swing_v=frame[1] & 0xF,
        swing_h=frame[2] >> 5,
        ifollow_temp=ifollow,
    )


def frame_to_ticks(frame: bytes) -> list[int]:
    """Broadlink tick list for a frame, built from the recorded template."""
    ticks = list(_TEMPLATE_TICKS)
    for i in range(176):
        new_bit = (frame[i // 8] >> (7 - i % 8)) & 1
        old_bit = (_TEMPLATE_FRAME[i // 8] >> (7 - i % 8)) & 1
        if new_bit != old_bit:
            ticks[5 + 2 * i] = _ONE_TICKS if new_bit else _ZERO_TICKS
    return ticks


def ticks_to_timings(ticks: list[int]) -> list[int]:
    """Signed microsecond timings: positive = pulse, negative = space."""
    out = []
    for i, t in enumerate(ticks):
        us = int(round(t * TICK_US))
        out.append(us if i % 2 == 0 else -us)
    return out


def build_timings(state: AcState) -> list[int]:
    """Raw timings in microseconds for a state (pulse > 0, space < 0)."""
    return ticks_to_timings(frame_to_ticks(build_frame(state)))
