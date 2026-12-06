"""Self-test for the (untested on hardware) Hisense variant of Kelon168."""
import sys
from functools import reduce
from operator import xor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "ir_climate"))
import kelon168 as k  # noqa: E402
import kelon168_hisense as h  # noqa: E402

assert h.TURBO_FRAME == k.power_frame()

# follow-up frames after the Turbo frame, cool/heat/dry/fan only at 24 C, fan auto
for mode, expected in {
    "cool": "83 06 00 82 00 00 8C 05 00 00 00 00 00 0B 00 02 00 00 18 00 1A",
    "heat": "83 06 00 80 00 00 8C 25 00 00 00 00 00 29 00 02 00 00 18 00 1A",
    "dry": "83 06 00 73 00 00 8C 28 00 00 00 00 00 D7 00 06 00 00 18 00 1E",
    "fan_only": "83 06 01 74 00 00 8C 2A 00 00 00 00 00 D3 00 06 00 00 18 00 1E",
}.items():
    assert h.state_after_turbo(mode, 24, "auto") == bytes.fromhex(expected), mode

# button frames: power toggle carries the power bit and the model byte follows the power state
for powered, model in ((True, 0x38), (False, 0x28)):
    f = h.button_frame("cool", 24, "low", powered=powered, command="power")
    assert (f[2], f[3], f[15], f[18]) == (0x07, 0x82, 0x01, model)
for command, button in (("mode", 6), ("temperature", 2), ("fan", 17)):
    f = h.button_frame("heat", 30, "high", powered=True, command=command)
    assert (f[2], f[3], f[15]) == (1, 0xE0, button)

for mode in h.MODES:
    for fan in h.FANS:
        for temp in range(h.MIN_TEMP, h.MAX_TEMP + 1):
            frames = [h.state_after_turbo(mode, temp, fan)] + [
                h.button_frame(mode, temp, fan, powered=p, command=c)
                for p in (True, False)
                for c in ("power", "temperature", "mode", "fan")
            ]
            for f in frames:
                assert len(f) == 21 and f[:2] == b"\x83\x06"
                assert f[13] == reduce(xor, f[2:13]) and f[20] == reduce(xor, f[14:20])
                t = h.frame_timings(f)
                assert len(t) == 343 and t[:2] == [9000, -4600] and t[98:100] == [560, -8000]
assert len(h.turbo_timings()) == 343 and h.turbo_timings()[:4] == [8308, -4527, 554, -1712]
print("kelon168 hisense variant OK (not verified on hardware)")
