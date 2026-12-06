# Coolix IR protocol

Notes for the Coolix family, reverse engineered from 13 captures of the remote of an
**Elco ELCO 15 / WMD12FXN** air conditioner (prod no 580798, type MSAFB-12HRN1-QC8, remote S08N3),
made with a Broadlink RM4 mini. The same remote also operates an **Electra A INV 170 / WMD12DCA**.
Coolix is a common OEM protocol; IRremoteESP8266 lists Beko and Midea units under it.

> **Reference code.** [`custom_components/ir_climate/coolix.py`](../custom_components/ir_climate/coolix.py)
> is the reference where this document and the code differ. `tests/test_coolix.py` checks the
> builder against the captured frames below.

## Message

48 bits, MSB first, **sent twice**. Every data byte is followed by its inverse, so a message is
`B2 4D`, then three data bytes each followed by their bitwise inverse:

```
B2 4D  fan ~fan  tempmode ~tempmode
```

Timings in Broadlink ticks (8192 / 269 us, about 30.45 us), 38 kHz carrier:

| Part | Mark | Space |
|------|-----:|------:|
| Header | 140 | 141 |
| Bit 0 | 17 | 17 |
| Bit 1 | 17 | 52 |
| After 48 bits | 17 | 166 (between the two repeats) |
| End of second repeat | 17 | 3333 (trailing gap, not needed when sending) |

A captured packet has 200 ticks; the integration sends 199 (it ends on the last mark).

## Fields

**Fan byte** `(fan << 5) | sensor`, where `sensor` is the low 5 bits:

| Fan | Bits | Byte (sensor = 1F) |
|-----|:----:|:------------------:|
| auto | 101 | `BF` |
| low | 100 | `9F` |
| medium | 010 | `5F` |
| high | 001 | `3F` |

In **dry** and **auto** modes the fan cannot be changed on the remote, and the byte is fixed `1F`.

**Temp/mode byte** `(temp code << 4) | mode`:

| Mode | Nibble |
|------|:------:|
| cool | `0` |
| dry | `4` |
| auto | `8` |
| heat | `C` |
| fan only | `4` with temp code `E` (byte `E4`) |

| Temp C | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 | 30 |
|--------|----|----|----|----|----|----|----|----|----|----|----|----|----|----|
| Code | 0 | 1 | 3 | 2 | 6 | 7 | 5 | 4 | C | D | 9 | 8 | A | B |

Confirmed on captures at 17, 18, 22 and 30. Dry and auto frames still carry the code for 22 (`7`).

**Fixed commands** (same `B2 4D` prefix): power off `B2 4D 7B 84 E0 1F`, swing toggle
`B2 4D 6B 94 E0 1F`. There is no power on command: any state frame turns the unit on, and the
remote's power button sends a state frame in the last used mode.

## Captured frames (test vectors)

| # | State | Frame |
|---|-------|-------|
| 1 | cool 22, fan auto | `B2 4D BF 40 70 8F` |
| 5 | cool 22, fan low | `B2 4D 9F 60 70 8F` |
| 6 | cool 22, fan high | `B2 4D 3F C0 70 8F` |
| 7 | heat 22, fan auto | `B2 4D BF 40 7C 83` |
| 8 | dry 22 | `B2 4D 1F E0 74 8B` |
| 9 | fan only, fan low | `B2 4D 9F 60 E4 1B` |
| 10 | power off | `B2 4D 7B 84 E0 1F` |
| 11 | auto 22 | `B2 4D 1F E0 78 87` |
| 12 | swing toggle | `B2 4D 6B 94 E0 1F` |
| 13 | cool 17, fan medium | `B2 4D 5F A0 00 FF` |

Captures 2 to 4 repeat the first and add other temperatures. Sending capture 1 from the blaster
turned the unit on.

## I Feel (not verified on the unit)

The low 5 bits of the fan byte carry the room sensor temperature in C (`1F` means "no value").
A frame that carries a reading also sets two "zone follow" bits: the first byte becomes `BA` (inverse
`45`) instead of `B2`, and bit 1 of the last data byte is set. Both facts were captured from the Elco
remote with its sensor active: `BA 45 56 A9 2E D1` is heat, 20 C, medium fan, room 22 C. The sensor
field matches the IRremoteESP8266 layout and the upstream `infrared-protocols` encoder. Readings are
clamped to 0-30 because `1F` is reserved. Early versions left the zone follow bits out; the unit may
have ignored the value because of that. The frame is identical to the remote's own, but the unit beeps and accepts it. The unit has no display, so its use of the reading was not observed.

## Cross-check against the upstream encoder

Home Assistant's `infrared-protocols` library has its own Coolix encoder (`commands/coolix.py`). It was compared
with `build_frame` in 2026-12 for all 560 combinations of mode, fan speed, temperature (17-30) and
I Feel sensor (none or a reading). The 24-bit state words were identical, including fan only
(mode nibble 4 with temperature code `E`) and the off word `B27BE0`. The sensor position in the fan byte
(`1F` means none) agrees with upstream, which gives the I Feel field an independent source, but it is
still not verified on a unit. Upstream uses nominal timings (header 4480, mark 560, one 1680, gap 5600);
this integration keeps the timings captured from the Elco remote, about 5 percent shorter.

## What the integration does not do

- **Swing:** it is a toggle, so the unit's position cannot be known and it is not exposed.
- **Receiving:** the integration only transmits, so the entity can be wrong after a button press on the real remote.

## Sources

- Captures from the Elco remote, 2026-12.
- [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) `ir_Coolix.h`, for the sensor field.
- [infrared-protocols](https://github.com/home-assistant-libs/infrared-protocols) `coolix.py`, used as a cross-check only.
