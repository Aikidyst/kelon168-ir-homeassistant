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
| **Kelon168** | Kelon, Hisense, Electra, Tadiran, Airwell, Emailair, Tornado | Verified on hardware: Tornado MASTER-17A PLUS (power on and off, mode, temperature, fan) |
| **Electra protocol** (untested) | Electra Classic INV 17 / AXW12DCS (remote YKR-M/003E), AEG, AUX, Centek, Electrolux, Frigidaire, Subtropic | **Untested.** Built from the IRremoteESP8266 layout only, never tried on a unit; the power bit and swing bits are guesses |
| **Kelon168, Hisense variant** (untested) | Hisense AST-09UW4RVETG00A (remote DG11R2-01) | **Untested.** Same protocol, driven with button frames and a three frame power off, following IRremoteESP8266 and an independent experimental integration; see [`docs/protocol-kelon168-hisense.md`](docs/protocol-kelon168-hisense.md) |
| **Coolix** | Elco (Electra) ELCO 15 / WMD12FXN, Electra A INV 170 / WMD12DCA, Beko and Midea units that send Coolix frames, and other Coolix remotes | Verified on an Elco (Electra) ELCO 15 / WMD12FXN; frames built from 13 captures of its remote (remote S08N3). The same remote also operates an Electra A INV 170 / WMD12DCA. Beko BINR 070/071 and Midea MS12FU / MSABAU-07 are listed as Coolix in IRremoteESP8266 but not tested here. Hardware test on the Elco: power on and off, cool, heat, dry, fan only, auto, temperature, and fan auto and high all work. The A INV 170 / WMD12DCA itself was not tested through the integration |

Coolix remotes send 48 bits twice, every byte followed by its inverse, starting `B2 4D`. Fan only is
mode 4 with temperature code `E`. There is no power on command (any state frame turns the unit on);
power off and swing are fixed frames, and swing is a toggle so it is not exposed. I Feel puts the
room temperature in the low 5 bits of the fan byte and sets the zone follow bits, matching a frame
captured from the Elco remote (the frame is identical to the remote's own; the unit beeps and accepts it, but it has no display, so its use of the value was not observed). Details are in [`docs/protocol-coolix.md`](docs/protocol-coolix.md).

Electra units are not all one protocol. In this project the Electra A INV 170 / WMD12DCA is Coolix,
Israeli Electra units are often Kelon168, and the YKR-remote units use the separate Electra protocol
(untested here). The older RC-3 Electra remotes use yet another protocol that is not supported.
Coolix is also used by Midea-built units sold under many brand names, so any unit whose remote sends
`B2 4D` should be tried with the Coolix model.

Not every Electra is Kelon168 or Coolix. To tell which family a unit uses, capture one frame from its
remote: `83 06` at the start is Kelon168, `B2 4D` is Coolix. Anything else (for example the
IRremoteESP8266 Electra protocol, remote YKR-*) is not supported yet.

Kelon168 remotes send 168 bits, with `0x83 0x06` as the first two bytes. See
[`docs/protocol.md`](docs/protocol.md).

| Feature | Haier AC176 | Kelon168 | Coolix |
|---------|:-----------:|:--------:|:------:|
| Cool / Heat / Dry / Fan only | yes | yes | yes |
| Auto mode | yes | no | yes |
| Temperature | 16-30 C | 16-30 C | 17-30 C |
| Fan Auto / Low / Medium / High | yes | yes | yes |
| Turbo / Quiet presets | yes | no | no |
| Vertical and horizontal swing | yes | no | no |
| I Follow / I Feel (room sensor sent to the unit) | yes | yes | yes |

---

## Requirements

- Home Assistant **2026.12** or newer (native infrared platform).
- An infrared emitter entity (domain `infrared`), for example a Broadlink RM4 mini or a Tuya IR blaster
  set up with [Tuya Local](https://github.com/make-all/tuya-local).
- Optional: a temperature sensor, to use I Follow / I Feel.

---

## Install

### From Home Assistant (Marketplace)

Open the repository in your Home Assistant with this button, install **IR Climate** and restart if
prompted. Then add the integration with the second button. Both use My Home Assistant.

[![Open the IR Climate repository in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Aikidyst&repository=ha-infrared-climate&category=integration)

[![Add IR Climate to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ir_climate)

Without the buttons, open **Settings > Marketplace > Add from link**, connect GitHub if prompted and
paste the repository URL:

```text
https://github.com/Aikidyst/ha-infrared-climate
```

Open **IR Climate**, install it and restart Home Assistant if prompted.

### HACS

Add `https://github.com/Aikidyst/ha-infrared-climate` as a custom repository (type *Integration*),
install **IR Climate** and restart Home Assistant.

### Manual

Copy `custom_components/ir_climate` into your Home Assistant `custom_components` folder and
restart.

## Set up

Settings > Devices & services > Add integration > **IR Climate**, then choose:

1. a name,
2. the model family,
3. the infrared emitter,
4. optionally, a temperature sensor.

Repeat for each air conditioner. You can change the emitter and the sensor later with
**Reconfigure**; the entry reloads by itself, no restart needed.

### Tested emitters

| Emitter | Result |
|---|---|
| Broadlink RM4 mini | Works, stable. Used for all hardware tests. |
| Tuya IR blaster (through [Tuya Local](https://github.com/make-all/tuya-local)) | Works. Tested with the Tadiran Air One INV (Haier AC176) by switching the entry's emitter. The blaster itself is less stable than the RM4 mini and sometimes drops offline, possibly because of Tuya's single local connection limit. While it is offline the climate entity shows as unavailable. |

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

## I Follow / I Feel controls

With a room temperature sensor configured, the device page has an **I Follow** switch and an **I Follow
interval** number (30-1800 seconds, the minimum time between updates sent to the unit). Both change
instantly, with no reconfiguring. The interval chosen in the integration options is only the starting
value.

## Repository layout

```
custom_components/ir_climate/   the integration
  __init__.py                   setup, shared runtime state
  config_flow.py                setup and options flow
  climate.py                    the climate entity (assumed state, I Follow resend)
  switch.py                     I Follow switch
  number.py                     I Follow interval number
  models.py                     one entry per protocol family
  command.py                    raw timings command sent through the emitter
  const.py                      constants
  protocol.py                   Haier AC176 frame builder
  kelon168.py                   Kelon168 frame builder
  kelon168_hisense.py           Kelon168 Hisense variant (untested)
  coolix.py                     Coolix frame builder
  electra.py                    Electra frame builder (untested)
  brand/                        icon
  strings.json, translations/   UI texts
docs/
  protocol.md                   Kelon168 protocol notes
  protocol-haier-ac176.md       Haier AC176 protocol notes
  protocol-coolix.md            Coolix protocol notes (Elco, Electra A INV 170)
  protocol-electra.md           Electra protocol notes (untested)
  protocol-kelon168-hisense.md  Kelon168 Hisense variant notes (untested)
tests/                          offline tests (no Home Assistant needed)
.github/workflows/validate.yml  hassfest, HACS check and tests
legacy/                         earlier Tuya and Broadlink script versions (history only)
hacs.json                       HACS metadata
```

Run the tests with `python3 -I tests/test_kelon168.py`, `python3 -I tests/test_kelon168_hisense.py`, `python3 -I tests/test_coolix.py`, `python3 -I tests/test_electra.py` and `python3 -I tests/test_entity_stub.py`.

---

## Adding a family

A new protocol is one frame builder plus one `ModelSpec` in `models.py`. The config flow, climate
entity and I Follow code stay the same. Open an issue with raw captures and the remote model if you
have a unit that is not listed. Most useful: heat and dry at several fan speeds, and the power
button.

---

## Sources and related projects

What each protocol is based on:

| Family | Basis |
|--------|-------|
| Haier AC176 | Captures from the Tadiran Air One INV 180 remote, see [`docs/protocol-haier-ac176.md`](docs/protocol-haier-ac176.md) |
| Kelon168 | Captures from the Tornado MASTER-17A PLUS remote, checked against the [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) `ir_Kelon` driver and the [original Kelon reverse engineering](https://blog.depau.eu/2021/06/12/ir-remote-reveng/) by Davide Depau |
| Coolix | 13 captures from the Elco (Electra) ELCO 15 / WMD12FXN remote. The I Feel frame (sensor field and zone follow bits) was captured from the remote and matches the IRremoteESP8266 layout; the unit accepts it with a beep, its use of the value was not observed |
| Electra protocol | IRremoteESP8266 `ir_Electra` layout only, untested |

Related projects and references:

- [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266): Arduino/ESP IR library with Kelon168, Coolix and Electra support (the supported brands list is [here](https://github.com/crankyoldgit/IRremoteESP8266/blob/master/SupportedProtocols.md))
- [darkimage404/hisense-kelon168-homeassistant](https://github.com/darkimage404/hisense-kelon168-homeassistant): an independent, experimental Kelon168 integration for Hisense units on the same infrared platform (LGPL-2.1); it credits this project for the Turbo power workaround
- [nikosavola/electrolux-ac-infrared](https://github.com/nikosavola/electrolux-ac-infrared): Electrolux units on the same 13-byte layout as our Electra model, reported working on hardware
- [home-assistant-libs/infrared-protocols](https://github.com/home-assistant-libs/infrared-protocols): the encoder library behind Home Assistant's infrared integrations; its Coolix encoder matches ours (checked, see [`docs/protocol-coolix.md`](docs/protocol-coolix.md))
- [ESPHome IR climate](https://esphome.io/components/climate/climate_ir.html): climate components for IR units, including Coolix
- [Home Assistant infrared entity platform](https://developers.home-assistant.io/docs/core/entity/infrared): the emitter and consumer model this integration follows
- [`legacy/`](legacy/README.md): the earlier Tuya local version and the Broadlink Jinja script this project grew from
- [Davide Depau's blog](https://blog.depau.eu/2021/06/12/ir-remote-reveng/): original Kelon reverse engineering writeup
- [Control Kelon/Electra/Tadiran AC with Tuya IR blaster](https://community.home-assistant.io/t/control-kelon-electra-tadiran-ac-with-tuya-ir-blaster-fully-reverse-engineered-kelon168-protocol/1012947): the community thread this project grew from
- [SmartIR](https://github.com/smartHomeHub/SmartIR): the long-standing code-file based alternative for Broadlink and other controllers

---

## License

MIT
