"""Logic test of climate.py / switch.py with stubbed Home Assistant classes.

This does not prove compatibility with a real HA (the sandbox cannot run 2026.12);
it checks that the entity builds the right frames for each service call.
"""
import asyncio, enum, importlib, sys, types
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1] / "custom_components"
sys.path.insert(0, str(ROOT))

# ---------- stubs ----------
class HVACMode(str, enum.Enum):
    OFF = "off"; HEAT = "heat"; COOL = "cool"; AUTO = "auto"; DRY = "dry"; FAN_ONLY = "fan_only"; HEAT_COOL = "heat_cool"
class ClimateEntityFeature(enum.IntFlag):
    TARGET_TEMPERATURE = 1; FAN_MODE = 8; PRESET_MODE = 16; SWING_MODE = 32; TURN_OFF = 128; TURN_ON = 256; SWING_HORIZONTAL_MODE = 512
class UnitOfTemperature(str, enum.Enum):
    CELSIUS = "°C"
class Base:
    def __init__(self, *a, **k): pass
    async def async_added_to_hass(self): pass
    def async_on_remove(self, f): self._removers = getattr(self, "_removers", []) + [f]
    def async_write_ha_state(self): self.writes = getattr(self, "writes", 0) + 1
    async def async_get_last_state(self): return None
class EntityBase(Base): pass
class RestoreStub(Base): pass
class SwitchStub(Base): pass
class EmitterConsumer(Base):
    async def _send_command(self, command): SENT.append(command)

SENT = []
specials = {
    "homeassistant.components.climate": dict(
        ATTR_HVAC_MODE="hvac_mode", FAN_AUTO="auto", FAN_HIGH="high", FAN_LOW="low", FAN_MEDIUM="medium",
        ClimateEntity=EntityBase, ClimateEntityFeature=ClimateEntityFeature, HVACMode=HVACMode),
    "homeassistant.components.infrared": dict(InfraredEmitterConsumerEntity=EmitterConsumer, DOMAIN="infrared", async_get_emitters=lambda h: []),
    "homeassistant.const": dict(ATTR_TEMPERATURE="temperature", STATE_UNAVAILABLE="unavailable", STATE_UNKNOWN="unknown", STATE_ON="on",
                                UnitOfTemperature=UnitOfTemperature, UnitOfTime=SimpleNamespace(SECONDS="s"), EntityCategory=SimpleNamespace(CONFIG="config"), Platform=SimpleNamespace(CLIMATE="climate", SWITCH="switch", NUMBER="number")),
    "homeassistant.core": dict(CALLBACK_TYPE=object, Event=object, EventStateChangedData=object, HomeAssistant=object, callback=lambda f: f),
    "homeassistant.helpers.device_registry": dict(DeviceInfo=lambda **k: k),
    "homeassistant.helpers.entity_platform": dict(AddConfigEntryEntitiesCallback=object),
    "homeassistant.helpers.event": dict(async_call_later=lambda h, s, a: (TIMERS.append((s, a)) or (lambda: None)),
                                        async_track_state_change_event=lambda h, ids, cb: (lambda: None)),
    "homeassistant.helpers.restore_state": dict(RestoreEntity=RestoreStub),
    "homeassistant.components.switch": dict(SwitchEntity=SwitchStub),
    "homeassistant.components.number": dict(NumberEntity=SwitchStub, NumberMode=SimpleNamespace(BOX="box")),
    "homeassistant.config_entries": dict(ConfigEntry=type("ConfigEntry", (), {"__class_getitem__": classmethod(lambda c, i: c)}), ConfigFlow=object, ConfigFlowResult=dict),
}
TIMERS = []
for name, attrs in specials.items():
    parts = name.split(".")
    for i in range(1, len(parts) + 1):
        n = ".".join(parts[:i])
        if n not in sys.modules:
            sys.modules[n] = types.ModuleType(n)
    sys.modules[name].__dict__.update(attrs)
sys.modules["infrared_protocols"] = types.ModuleType("infrared_protocols")
cmds = types.ModuleType("infrared_protocols.commands")
class Command:
    def __init__(self, *, modulation, repeat_count=0): self.modulation = modulation; self.repeat_count = repeat_count
cmds.Command = Command
sys.modules["infrared_protocols.commands"] = cmds

pkg = importlib.import_module("ir_climate")
climate = importlib.import_module("ir_climate.climate")
switch = importlib.import_module("ir_climate.switch")
from ir_climate import protocol as p  # noqa: E402


from ir_climate import kelon168 as kl  # noqa: E402
from ir_climate.models import MODELS  # noqa: E402

def new_entity(model="air_one_inv", sensor="sensor.room", options=None):
    data = {"infrared_emitter_entity_id": "infrared.rm4m", "model": model, "name": "AC"}
    if sensor: data["temperature_sensor_entity_id"] = sensor
    entry = SimpleNamespace(entry_id="abc", data=data, options=options or {},
                            runtime_data=pkg.IrClimateRuntimeData(spec=MODELS[model], ifollow_interval=float((options or {}).get('ifollow_interval', 180))))
    ent = climate.IrClimate(entry)
    states = {"sensor.room": SimpleNamespace(state="23.6")}
    ent.hass = SimpleNamespace(states=SimpleNamespace(get=lambda e: states.get(e)))
    return entry, ent, states

def air(**kw):
    return p.build_timings(p.AcState(**kw))

async def air_one():
    SENT.clear()
    entry, ent, states = new_entity()
    await ent.async_added_to_hass()
    # changes while off are recorded, nothing sent
    await ent.async_set_temperature(temperature=27)
    await ent.async_set_preset_mode("turbo")
    await ent.async_set_fan_mode("high")
    assert SENT == []
    await ent.async_set_hvac_mode(climate.HVACMode.HEAT)
    assert len(SENT) == 1
    assert SENT[-1].get_raw_timings() == air(mode="heat", temp=27, fan="high", function="turbo", power=True, swing_v=6, swing_h=0)
    f = p.build_frame(p.AcState(mode="heat", temp=27, fan="high", function="turbo", swing_v=6))
    assert f.hex() == "59b60c004b20408000000000084eb7004000000000f7", f.hex()
    await ent.async_set_swing_mode("airflow_top")
    await ent.async_set_swing_horizontal_mode("right_max")
    assert SENT[-1].get_raw_timings() == air(mode="heat", temp=27, fan="high", function="turbo", swing_v=1, swing_h=6)
    await ent.async_set_preset_mode("none")
    sw = switch.IFollowSwitch(entry)
    await sw.async_turn_on()
    assert SENT[-1].get_raw_timings() == air(mode="heat", temp=27, fan="high", swing_v=1, swing_h=6, ifollow_temp=24)
    # same whole degree: nothing scheduled
    t0 = len(TIMERS); states["sensor.room"] = SimpleNamespace(state="24.4")
    ent._async_sensor_changed(None); assert len(TIMERS) == t0
    # a new degree right after a send waits for the rest of the interval
    states["sensor.room"] = SimpleNamespace(state="25.2")
    ent._async_sensor_changed(None); assert len(TIMERS) == t0 + 1 and 170 < TIMERS[-1][0] <= 180, TIMERS[-1][0]
    # further changes while a resend is pending schedule nothing more
    ent._async_sensor_changed(None); assert len(TIMERS) == t0 + 1
    n = len(SENT)
    await TIMERS[-1][1](None); assert len(SENT) == n + 1
    assert SENT[-1].get_raw_timings() == air(mode="heat", temp=27, fan="high", swing_v=1, swing_h=6, ifollow_temp=25)
    await sw.async_turn_off()
    await ent.async_turn_off()
    assert SENT[-1].get_raw_timings() == air(mode="heat", temp=27, fan="high", swing_v=1, swing_h=6, power=False)
    await ent.async_turn_on()
    assert SENT[-1].get_raw_timings() == air(mode="heat", temp=27, fan="high", swing_v=1, swing_h=6)
    await ent.async_set_temperature(temperature=22, hvac_mode=climate.HVACMode.COOL)
    assert SENT[-1].get_raw_timings() == air(mode="cool", temp=22, fan="high", swing_v=1, swing_h=6)
    tm = SENT[-1].get_raw_timings(); assert len(tm) == 357 and tm[0] > 0 and tm[1] < 0 and tm[-1] > 0
    assert SENT[-1].modulation == 38000
    st = ent._attr_supported_features
    assert st & climate.ClimateEntityFeature.PRESET_MODE and st & climate.ClimateEntityFeature.SWING_HORIZONTAL_MODE
    # interval option
    entry2, ent2, states2 = new_entity(options={"ifollow_interval": 60})
    entry2.runtime_data.ifollow_changed = ent2._async_ifollow_changed
    await ent2.async_turn_on(); sw2 = switch.IFollowSwitch(entry2); await sw2.async_turn_on()
    states2["sensor.room"] = SimpleNamespace(state="26.0")
    t0 = len(TIMERS); ent2._async_sensor_changed(None)
    assert len(TIMERS) == t0 + 1 and 50 < TIMERS[-1][0] <= 60, TIMERS[-1][0]
    # the number entity changes the interval live, no reconfigure
    import ir_climate.number as number
    num = number.IFollowInterval(entry2)
    assert num.native_value == 60.0
    await num.async_set_native_value(120)
    states2["sensor.room"] = SimpleNamespace(state="27.0")
    ent2._ifollow_timer = None
    await ent2._async_send()
    t0 = len(TIMERS); states2["sensor.room"] = SimpleNamespace(state="28.0"); ent2._async_sensor_changed(None)
    assert len(TIMERS) == t0 + 1 and 110 < TIMERS[-1][0] <= 120, TIMERS[-1][0]
    print("air one OK, frames:", len(SENT))

def kel(**kw):
    return kl.build_timings(kl.AcState(**kw))

async def kelon():
    SENT.clear()
    entry, ent, states = new_entity("kelon168")
    await ent.async_added_to_hass()
    f = ent._attr_supported_features
    assert not f & climate.ClimateEntityFeature.PRESET_MODE and not f & climate.ClimateEntityFeature.SWING_MODE
    assert climate.HVACMode.AUTO not in ent._attr_hvac_modes
    # recorded while off
    await ent.async_set_temperature(temperature=22); await ent.async_set_fan_mode("low")
    assert SENT == []
    # turn on: power frame, then state
    await ent.async_set_hvac_mode(climate.HVACMode.COOL)
    assert [c.get_raw_timings() for c in SENT] == [kl.power_timings(), kel(mode="cool", temp=22, fan="low")]
    SENT.clear()
    # while on: just the state frame
    await ent.async_set_temperature(temperature=25)
    assert [c.get_raw_timings() for c in SENT] == [kel(mode="cool", temp=25, fan="low")]
    SENT.clear()
    # I Feel on
    sw = switch.IFollowSwitch(entry); await sw.async_turn_on()
    assert [c.get_raw_timings() for c in SENT] == [kel(mode="cool", temp=25, fan="low", ifeel_temp=24)]
    await sw.async_turn_off(); SENT.clear()
    # off: power frame then off frame; off again sends nothing
    await ent.async_turn_off()
    assert [c.get_raw_timings() for c in SENT] == [kl.power_timings(), kl.off_timings()]
    SENT.clear(); await ent.async_turn_off(); assert SENT == []
    assert SENT == [] and ent._attr_hvac_mode == climate.HVACMode.OFF
    await ent.async_set_hvac_mode(climate.HVACMode.HEAT)
    assert SENT[-1].get_raw_timings() == kel(mode="heat", temp=25, fan="low")
    print("kelon168 OK")

from ir_climate import coolix as cx  # noqa: E402

def cool(**kw):
    return cx.build_timings(cx.AcState(**kw))

async def coolix_model():
    SENT.clear()
    entry, ent, states = new_entity("coolix")
    await ent.async_added_to_hass()
    assert climate.HVACMode.AUTO in ent._attr_hvac_modes
    assert ent._attr_min_temp == 17.0
    await ent.async_set_temperature(temperature=17); await ent.async_set_fan_mode("medium")
    assert SENT == []
    await ent.async_set_hvac_mode(climate.HVACMode.COOL)
    assert [c.get_raw_timings() for c in SENT] == [cool(mode="cool", temp=17, fan="medium")]
    SENT.clear()
    sw = switch.IFollowSwitch(entry); await sw.async_turn_on()
    assert [c.get_raw_timings() for c in SENT] == [cool(mode="cool", temp=17, fan="medium", sensor_temp=24)]
    await sw.async_turn_off(); SENT.clear()
    await ent.async_turn_off()
    assert [c.get_raw_timings() for c in SENT] == [cx.off_timings()]
    SENT.clear(); await ent.async_turn_off(); assert SENT == []
    await ent.async_set_hvac_mode(climate.HVACMode.HEAT)
    assert SENT[-1].get_raw_timings() == cool(mode="heat", temp=17, fan="medium")
    tm = SENT[-1].get_raw_timings(); assert len(tm) == 199 and tm[0] > 0 and tm[-1] > 0
    print("coolix OK")

from ir_climate import electra as el  # noqa: E402

async def electra_model():
    SENT.clear()
    entry, ent, states = new_entity("electra")
    await ent.async_added_to_hass()
    await ent.async_set_temperature(temperature=26)
    assert SENT == []
    await ent.async_set_hvac_mode(climate.HVACMode.COOL)
    assert SENT[-1].get_raw_timings() == el.build_timings(el.AcState("cool", 26, "auto", True))
    await ent.async_turn_off()
    assert SENT[-1].get_raw_timings() == el.build_timings(el.AcState("cool", 26, "auto", False))
    SENT.clear(); await ent.async_turn_off(); assert SENT == []
    print("electra OK")

from ir_climate import kelon168_hisense as hs  # noqa: E402

async def hisense_model():
    SENT.clear()
    entry, ent, states = new_entity("kelon168_hisense")
    await ent.async_added_to_hass()
    assert climate.HVACMode.AUTO not in ent._attr_hvac_modes
    await ent.async_set_temperature(temperature=26); await ent.async_set_fan_mode("low")
    assert SENT == []
    await ent.async_set_hvac_mode(climate.HVACMode.HEAT)
    assert [c.get_raw_timings() for c in SENT] == [hs.turbo_timings(), hs.frame_timings(hs.state_after_turbo("heat", 26, "low"))]
    SENT.clear()
    await ent.async_set_temperature(temperature=27)
    assert [c.get_raw_timings() for c in SENT] == [hs.frame_timings(hs.button_frame("heat", 27, "low", powered=True, command="temperature"))]
    SENT.clear()
    await ent.async_set_fan_mode("high")
    assert [c.get_raw_timings() for c in SENT] == [hs.frame_timings(hs.button_frame("heat", 27, "high", powered=True, command="fan"))]
    SENT.clear()
    await ent.async_turn_off()
    assert [c.get_raw_timings() for c in SENT] == [
        hs.turbo_timings(),
        hs.frame_timings(hs.button_frame("fan_only", 27, "high", powered=True, command="mode")),
        hs.frame_timings(hs.button_frame("fan_only", 27, "high", powered=False, command="power"))]
    SENT.clear(); await ent.async_turn_off(); assert SENT == []
    print("hisense variant OK")

async def main():
    await air_one()
    await kelon()
    await coolix_model()
    await electra_model()
    await hisense_model()

asyncio.run(main())
