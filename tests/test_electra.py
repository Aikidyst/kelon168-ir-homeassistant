"""Self-test for the (untested on hardware) Electra frame builder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "ir_climate"))
import electra as e  # noqa: E402

for mode in e.MODES:
    for fan in e.FANS:
        for temp in range(e.MIN_TEMP, e.MAX_TEMP + 1):
            for power in (True, False):
                for sensor in (None, 24):
                    s = e.AcState(mode, temp, fan, power, sensor)
                    f = e.build_frame(s)
                    assert len(f) == 13 and f[0] == 0xC3 and f[12] == sum(f[:12]) % 256
                    d = e.decode_frame(f)
                    assert (d["mode"], d["temp"], d["fan"], d["power"], d["sensor"]) == (
                        mode, temp, fan, power, sensor), (s, d)
                    t = e.build_timings(s)
                    assert len(t) == 2 + 13 * 16 + 1 and t[0] > 0 and t[-1] > 0
f = e.build_frame(e.AcState("cool", 24, "auto"))
assert f[1] >> 3 == 16 and f[4] >> 5 == 5 and f[6] >> 5 == 1
print("electra frames OK (not verified on hardware)")
