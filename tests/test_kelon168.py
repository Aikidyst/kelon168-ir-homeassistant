"""Self-test for the KELON168 frame builder (no Home Assistant needed)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "ir_climate"))
import kelon168 as k  # noqa: E402


def parity(frame: bytes) -> int:
    out = 0
    for bit in range(8):
        ones = sum((v >> bit) & 1 for v in list(frame[:13]) + [133])
        out |= (ones & 1) << bit
    return out


for mode in k.MODES:
    for fan in k.FANS:
        for temp in range(k.MIN_TEMP, k.MAX_TEMP + 1):
            for ifeel in (None, 24):
                f = k.build_frame(k.AcState(mode, temp, fan, ifeel))
                assert len(f) == 21 and f[0] == 0x83 and f[1] == 0x06
                assert f[13] == parity(f)
                assert len(k.build_timings(k.AcState(mode, temp, fan, ifeel))) == 343
assert k.build_frame(k.AcState("cool", 24, "auto"))[3] == (24 - 16) * 16 + 2
# fixed frames: Turbo (byte 5 = 0x90, byte 6 = 0x8C, byte 7 = 0x38) and the power toggle frame
tf, of = k.power_frame(), k.off_frame()
assert len(tf) == len(of) == 21
assert tf[:8] == bytes([131, 6, 1, 2, 0, 0x90, 0x8C, 0x38]) and tf[13] == parity(tf)
assert of[:8] == bytes([131, 6, 7, 0x72, 0, 0, 0x92, 0x16]) and of[13] == parity(of) == 0xF1
assert of[15] == 1 and of[20] == 9
assert len(k.power_timings()) == len(k.off_timings()) == 343
print("kelon168 frames OK")
