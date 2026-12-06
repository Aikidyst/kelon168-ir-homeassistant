"""KELON168 variant for Hisense units (AST-09UW4RVETG00A, remote DG11R2-01). UNTESTED here.

Same protocol and frame size as kelon168.py, but a different way of driving the unit, taken from the
IRremoteESP8266 Kelon layout and from the reports of an independent, experimental integration that
runs on a real Hisense unit (power control there is still described as experimental). Nothing in this
project was captured from or sent to such a unit. Pure Python, no Home Assistant imports.

Differences from the Tornado/Tadiran behaviour in kelon168.py:

* A normal change while the unit is on sends a "button" frame: byte 6 is 0x80, byte 7 is 0, and byte 15
  names the button (temperature 0x02, mode 0x06, fan 0x11, power 0x01). Byte 2 bit 2 is the power
  toggle. Byte 18 is 0x38 while the unit is on and 0x28 while it is off. Byte 13 is the XOR of bytes
  2-12 and byte 20 the XOR of bytes 14-19.
* Power on: the Turbo frame (identical to kelon168.power_frame), then a state frame with byte 6 = 0x8C
  and byte 18 = 0x18.
* Power off: the Turbo frame, a fan only mode button frame, then the power toggle button frame, with
  350 ms between frames.
* Timings are the nominal ones of the library (9000/4600 header, 560 mark, 1680 or 600 space, 8000 gap),
  except for the Turbo frame, which uses the measured durations of its capture.
* The room sensor is not sent: this variant has no I Feel.
"""
from __future__ import annotations

from functools import reduce
from operator import xor

MODULATION_HZ = 38000
MODES = ("cool", "heat", "dry", "fan_only")
FANS = ("auto", "low", "medium", "high")
MIN_TEMP = 16
MAX_TEMP = 30
FRAME_DELAY = 0.35  # seconds between the frames of one power sequence

_MODE_BITS = {"heat": 0, "cool": 2, "dry": 3, "fan_only": 4}
_FAN_BITS = {"auto": 0, "low": 3, "medium": 2, "high": 1}
_BUTTON = {"power": 0x01, "temperature": 0x02, "mode": 0x06, "fan": 0x11}
_AUTO_BYTE7 = {"heat": 0x25, "cool": 0x05, "fan_only": 0x2A}

# The Turbo frame, identical to TURBO_FRAME.
TURBO_FRAME = bytes.fromhex("83 06 01 02 00 90 8C 38 00 00 00 00 00 27 00 04 00 00 08 00 0C")

_HEADER = (9000, -4600)
_MARK, _ONE, _ZERO, _GAP = 560, -1680, -600, -8000
# measured durations of the Turbo capture, keyed by the nominal ones
_MEASURED = {9000: 8308, -4600: -4527, 560: 554, -1680: -1712, -600: -554, -8000: -8308}


def _seal(frame: bytearray) -> bytes:
    frame[13] = reduce(xor, frame[2:13], 0)
    frame[20] = reduce(xor, frame[14:20], 0)
    return bytes(frame)


def button_frame(mode: str, temp: int, fan: str, *, powered: bool, command: str) -> bytes:
    """The frame for one remote button press with the given settings."""
    temp = max(MIN_TEMP, min(MAX_TEMP, int(temp)))
    frame = bytearray(21)
    frame[:2] = b"\x83\x06"
    frame[2] = _FAN_BITS[fan] | (0x04 if command == "power" else 0)
    frame[3] = ((temp - MIN_TEMP) << 4) | _MODE_BITS[mode]
    frame[6] = 0x80
    frame[15] = _BUTTON[command]
    frame[18] = 0x38 if powered else 0x28
    return _seal(frame)


def state_after_turbo(mode: str, temp: int, fan: str) -> bytes:
    """The state frame sent right after the Turbo frame when switching on."""
    if mode in ("dry", "fan_only"):
        temp = 23
    command = "mode"
    if mode in ("heat", "cool"):
        command = "temperature" if fan == "auto" else "fan"
    frame = bytearray(button_frame(mode, temp, fan, powered=True, command=command))
    frame[6] = 0x8C
    if mode == "dry":
        frame[2] = 0
        frame[7] = 0x28
    elif fan == "auto":
        frame[7] = _AUTO_BYTE7[mode]
        if mode == "fan_only":
            frame[2] = 1
    else:
        frame[7] = 0x32 if fan == "low" else 0x2E
    frame[18] = 0x18
    return _seal(frame)


def _signed_timings(frame: bytes, measured: bool = False) -> list[int]:
    out = list(_HEADER)
    for index, value in enumerate(frame):
        if index in (6, 14):
            out += [_MARK, _GAP]
        for bit in range(8):
            out += [_MARK, _ONE if value & (1 << bit) else _ZERO]
    out.append(_MARK)
    return [_MEASURED[v] for v in out] if measured else out


def frame_timings(frame: bytes) -> list[int]:
    return _signed_timings(frame)


def turbo_timings() -> list[int]:
    return _signed_timings(TURBO_FRAME, measured=True)
