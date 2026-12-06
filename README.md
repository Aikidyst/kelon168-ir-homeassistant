# IR Climate for Home Assistant

Control infrared air conditioners from Home Assistant as a normal **climate** entity, through any
emitter that supports Home Assistant's native **infrared** platform. No cloud, no helpers, no
scripts, and no dependence on a particular blaster brand: the integration builds each IR frame
itself and hands it to whichever emitter you pick.

Each air conditioner is its own config entry, so several units can share one emitter.

---

## Supported units

Support is by IR protocol family. The brand names below are the ones reported for each family, not
a guarantee: check that your remote matches before relying on it.

| Family | Typical brands | Tested on |
|--------|----------------|-----------|
| **Haier AC176** | Tadiran Air One INV | Tadiran Air One INV 180 (working: cool, heat, dry, fan, turbo, quiet, swing, I Follow) |
| **Kelon168** | Kelon, Hisense, Electra, Tadiran, Airwell, Emailair, Tornado | Frames verified against a previous implementation that ran a Tornado MASTER-17A PLUS; the native entity on that unit is still being confirmed |

Kelon168 remotes send 168 bits, with `0x83 0x06` as the first two bytes. See
[`docs/protocol.md`](docs/protocol.md).

| Feature | Haier AC176 | Kelon168 |
|---------|:-----------:|:--------:|
| Cool / Heat / Dry / Fan only | yes | yes |
| Auto mode | yes | no |
| Temperature | 16-30 C | 16-30 C |
| Fan Auto / Low / Medium / High | yes | yes |
| Turbo / Quiet presets | yes | no |
| Vertical and horizontal swing | yes | no |
| I Follow / I Feel (room sensor sent to the unit) | yes | yes |

---

## Requirements

- Home Assistant **2026.12** or newer (native infrared platform).
- An infrared emitter entity (domain `infrared`), for example a Broadlink RM4 mini.
- Optional: a temperature sensor, to use I Follow / I Feel.

---

## Install

**HACS:** add this repository as a custom repository (type *Integration*), install **IR Climate**,
restart Home Assistant.

**Manual:** copy `custom_components/ir_climate` into your Home Assistant `custom_components`
folder and restart.

## Set up

Settings > Devices & services > Add integration > **IR Climate**, then choose:

1. a name,
2. the model family,
3. the infrared emitter,
4. optionally, a temperature sensor.

Repeat for each air conditioner. You can change the emitter and the sensor later with
**Reconfigure**.

---

## How it behaves

- **Assumed state.** Infrared is one way, so the entity shows what it last sent. If someone uses the
  physical remote, the entity can drift.
- **Changes while off** are remembered and go out with the next power-on.
- **I Follow / I Feel.** With a sensor configured, a switch puts the room temperature into every
  frame. When the sensor changes and stays steady, the frame is sent again after 180 seconds.
  If the sensor is unavailable, no value is sent.
- **Kelon168 power.** These units have no power bit in the state frame. Switching on sends the power
  frame and then the state frame; switching off sends the power frame and then the off frame.

---

## Repository layout

```
custom_components/ir_climate/   the integration
  models.py                     one entry per protocol family
  protocol.py                   Haier AC176 frame builder
  kelon168.py                   Kelon168 frame builder
docs/protocol.md                Kelon168 protocol notes
tests/                          offline tests (no Home Assistant needed)
```

Run the tests with `python3 -I tests/test_kelon168.py` and `python3 -I tests/test_entity_stub.py`.

---

## Adding a family

A new protocol is one frame builder plus one `ModelSpec` in `models.py`. The config flow, climate
entity and I Follow code stay the same. Open an issue with raw captures and the remote model if you
have a unit that is not listed. Most useful: heat and dry at several fan speeds, and the power
button.

---

## Related projects

- [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266): Arduino/ESP IR library with Kelon168 support
- [Davide Depau's blog](https://blog.depau.eu/2021/06/12/ir-remote-reveng/): original Kelon reverse engineering writeup

## License

MIT
