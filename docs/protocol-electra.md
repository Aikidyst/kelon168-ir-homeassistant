# Electra protocol (untested)

> **Status: untested.** Nothing in this project was captured from, or sent to, a unit using this
> protocol. The model exists so that owners of these units can try it. The layout comes from the
> [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) `ir_Electra.h` and
> `ir_Electra.cpp` sources, and the library's own notes are uncertain about the bit order.
> [`custom_components/ir_climate/electra.py`](../custom_components/ir_climate/electra.py) is the
> reference where this document and the code differ.

Listed by the library under this protocol: Electra Classic INV 17 / AXW12DCS (remote YKR-M/003E),
AEG, AUX, Centek, Electrolux, Frigidaire and Subtropic units. It is **not** the protocol of the Electra
A INV 170 / WMD12DCA, which uses [Coolix](protocol-coolix.md), and it is not the older RC-3 Electra
remote or the Israeli Kelon168 units.

## Message

13 bytes, each sent LSB first, sent once. Timings in microseconds, 38 kHz:

| Part | Mark | Space |
|------|-----:|------:|
| Header | 9166 | 4470 |
| Bit 0 | 646 | 547 |
| Bit 1 | 646 | 1647 |
| End | 646 | |

## Bytes

Bit fields from the least significant bit up:

| Byte | Content |
|------|---------|
| 0 | `0xC3` fixed |
| 1 | bits 0-2 vertical swing (0 on, 7 off); bits 3-7 temperature minus 8 (16-32 C) |
| 2 | bits 5-7 horizontal swing (0 on, 7 off) |
| 3 | bit 6 sensor update |
| 4 | bits 5-7 fan: auto 5, low 3, medium 2, high 1 |
| 5 | bit 6 turbo, bit 7 quiet |
| 6 | bit 3 I Feel; bits 5-7 mode: auto 0, cool 1, dry 2, heat 4, fan only 6 |
| 7 | I Feel sensor temperature plus `0x4A` (0 when off) |
| 9 | bit 2 clean, bit 5 power |
| 11 | light toggle, `0x08` default |
| 12 | sum of bytes 0 to 11, modulo 256 |

## Independent confirmation

[nikosavola/electrolux-ac-infrared](https://github.com/nikosavola/electrolux-ac-infrared) uses the same
13-byte layout for Electrolux portable and window units, and reports it working on real hardware
(EXP26U339HW, EXP26U558CW, EXP28U340CW, EXP34U338HW). Its header `0xC3`, temperature offset, fan, mode,
swing and power fields agree with this document, and its power bit is absolute, as guessed below. Its
timings are nominally 9000/4500 header, mark 563, one 1690, zero 538. It does not use I Feel. This
confirms the layout, not this integration: the Electra model here is still untested.

## Guesses in the integration

- Power is sent as an absolute bit; it may be a toggle on real units.
- Swing is sent as "off" (`7`).
- The sensor byte is 0 when I Feel is off.

`tests/test_electra.py` only checks layout, checksum and round-trip decoding.
