"""Self-test for the Coolix frame builder, using frames captured from the Elco remote."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "ir_climate"))
import coolix as c  # noqa: E402

A = c.AcState
CAPTURED = [
    (A("cool", 22, "auto"), "B24DBF407 08F"),
    (A("cool", 22, "low"), "B24D9F607 08F"),
    (A("cool", 22, "high"), "B24D3FC07 08F"),
    (A("heat", 22, "auto"), "B24DBF407C83"),
    (A("dry", 22, "auto"), "B24D1FE0748B"),
    (A("fan_only", 22, "low"), "B24D9F60E41B"),
    (A("auto", 22, "auto"), "B24D1FE07887"),
    (A("cool", 17, "medium"), "B24D5FA000FF"),
]
for state, hexs in CAPTURED:
    want = bytes.fromhex(hexs.replace(" ", ""))
    got = c.build_frame(state)
    assert got == want, (state, got.hex(), want.hex())
# I Feel frame captured from the Elco remote with its sensor active: heat 20, medium fan, room 22 C.
# The remote also sets the zone follow bits (first byte BA, bit 1 of the last data byte).
ifeel = c.build_frame(A("heat", 20, "medium", 22))
assert ifeel == bytes.fromhex("BA4556A92ED1"), ifeel.hex()
assert c.decode_frame(ifeel) == {
    "mode": "heat", "temp": 20, "fan": "medium", "sensor": 22, "zone_follow": True,
}
# without a sensor value the zone follow bits stay clear
assert c.build_frame(A("heat", 20, "medium"))[0] == 0xB2
assert c.OFF_FRAME == bytes.fromhex("B24D7B84E01F")
assert c.SWING_FRAME == bytes.fromhex("B24D6B94E01F")

# every frame is self consistent, decodes back, and has 199 ticks (two 99 tick messages and a gap)
for mode in c.MODES:
    for fan in c.FANS:
        for temp in range(c.MIN_TEMP, c.MAX_TEMP + 1):
            for sensor in (None, 25):
                s = A(mode, temp, fan, sensor)
                f = c.build_frame(s)
                d = c.decode_frame(f)
                assert d["mode"] == mode and d["sensor"] == sensor
                if mode != "fan_only":
                    assert d["temp"] == temp
                if mode not in ("dry", "auto"):
                    assert d["fan"] == fan
                t = c.frame_to_ticks(f)
                assert len(t) == 199 and len(c.build_timings(s)) == 199
assert c.decode_frame(c.OFF_FRAME) == {"command": "off"}
print("coolix frames OK")
