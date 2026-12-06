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
assert k.power_timings() and k.off_timings()
print("kelon168 frames OK")
