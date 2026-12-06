# Haier AC176 family (Tadiran Air One INV)

Reverse-engineered from the original remote of a Tadiran Air One INV 180. The reference
implementation is
[`custom_components/ir_climate/protocol.py`](../custom_components/ir_climate/protocol.py), checked
against 49 captures of the remote.

## Frame

22 bytes, sent MSB first, 38 kHz carrier.

| Byte | Meaning |
|------|---------|
| 0 | `0x59` model |
| 1 | high nibble = temperature - 16, low nibble = vertical swing position |
| 2 | bits 7-5 = horizontal swing, low 5 bits fixed `0x0C` |
| 3 | 0 |
| 4 | bit 6 = power, low 6 bits = clock (the unit ignores it) |
| 5 | fan code << 5 (auto 5, low 3, medium 2, high 1) |
| 6 | `0x40` turbo, `0x80` quiet, otherwise 0 |
| 7 | mode: cool `0x20`, dry `0x40`, heat `0x80`, fan only `0xC0`, auto `0x00` |
| 8 | 0 |
| 9 | I Follow sensor temperature + 10 (0 when off); `0x80` in auto mode |
| 10-11 | 0 |
| 12 | button flag, 1 normally and 8 for turbo or quiet (the unit ignores it) |
| 13 | sum of bytes 0-12, modulo 256 |
| 14 | `0xB7` |
| 15 | 0 |
| 16 | fan mirror (low `0xC0`, medium `0x80`, high `0x40`, auto 0), plus 2 while I Follow is on |
| 17-20 | 0 |
| 21 | sum of bytes 14-20, modulo 256 |

## Vertical swing (byte 1, low nibble)

auto `0xC`, low `0xA`, low-mid `0x8`, mid `0x6`, upper-mid `0x4`, up `0x2`,
airflow top `0x1`, airflow low `0x3`.

## Horizontal swing (byte 2, bits 7-5)

center 0, left max 3, left 4, right 5, right max 6, auto 7.

## Details

- **Power is a bit, not a toggle.** Byte 4 bit 6 carries the absolute power state, so switching on
  or off is a single frame. There is no separate power frame.
- **Temperature.** 16-30 C. Auto mode always sends 26, and dry and fan only send 24.
- **I Follow.** The room sensor temperature goes into byte 9 (plus 10) and adds 2 to byte 16.
- **Timings.** The unit is timing sensitive, so they are not computed from scratch. They come
  from a recorded frame of the remote (cool 25, auto fan) in Broadlink ticks, and only the spaces
  of bits that differ from it are replaced (zero = 19 ticks, one = 53). A tick is 8192 / 269 us,
  about 30.45 us.
