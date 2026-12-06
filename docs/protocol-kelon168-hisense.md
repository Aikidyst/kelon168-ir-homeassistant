# Kelon168, Hisense variant (untested)

> **Status: untested.** Nothing here was captured from, or sent to, a Hisense unit by this project.
> The variant follows the Kelon layout of [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266)
> (`ir_Kelon`) and the behaviour reported by an independent, experimental integration
> ([darkimage404/hisense-kelon168-homeassistant](https://github.com/darkimage404/hisense-kelon168-homeassistant)),
> which runs on a real Hisense unit and still calls its power sequence experimental. That project is
> LGPL-2.1; no code was taken from it, only the byte values and sequence, which I re-implemented
> and checked against its output. The reference code here is
> [`kelon168_hisense.py`](../custom_components/ir_climate/kelon168_hisense.py).

Libraries list the **Hisense AST-09UW4RVETG00A** under Kelon168; the remote is **DG11R2-01**.

## Comparison with the Tornado / Tadiran behaviour

Both use the same 21-byte frame (`83 06 …`), the same field positions for fan (byte 2), temperature
and mode (byte 3), the same byte 7 mode and fan code, and the same checksum rule for byte 13. The Turbo
frame is identical. They differ in these points:

| | Tornado / Tadiran (`kelon168.py`, verified) | Hisense variant (untested) |
|---|---|---|
| Normal change while on | one full state frame | one **button** frame: byte 6 `0x80`, byte 7 `0`, byte 15 names the button (temperature `02`, mode `06`, fan `11`) |
| State frame after Turbo | byte 6 `0x92`, byte 18 `0x08` | byte 6 `0x8C`, byte 18 `0x18` |
| Byte 18 in button frames | not used | `0x38` while on, `0x28` while off |
| Power on | Turbo frame, then the state frame | Turbo frame, then the state frame above |
| Power off | Turbo frame, then the off frame (`83 06 07 72 … 92 16 … 09`, captured from the Tornado) | Turbo frame, a fan only mode button frame, then the power toggle button frame (byte 2 bit 2 set, byte 15 `01`) |
| Pause between frames | none | 350 ms |
| Timings | ticks of the capture (header 286/145) | nominal 9000/4600 header, 560 mark, 1680 or 600 space, 8000 gap; the Turbo frame uses its measured durations |
| Dry and fan only temperature | `112 + mode` | follow-up frame uses temperature 23, button frames use the selected one |
| I Feel / room sensor | sent to the unit | not sent |
| Auto mode | no | no |

## Checks

`tests/test_kelon168_hisense.py` checks the follow-up frames after the Turbo frame, the button frame
bytes, the checksums and the timing structure. Separately, I compared every frame and timing from this
module with the independent implementation for all modes, fan speeds and temperatures, and they were
identical (1,920 frame checks). That shows the two agree, not that either works on a given unit.

## If it does not work on your unit

Capture the remote's own frames for power on and power off and compare them with the table, then open an
issue with the unit and remote model. The Tornado/Tadiran model is the other Kelon168 option.
