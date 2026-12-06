# Legacy files (history only)

**KELON168 IR generator for a local Tuya blaster and for the Broadlink RM4 mini.**

These files are kept for history. They are **not part of the integration**, are not maintained, and
are not used by HACS. The current integration is in
[`custom_components/ir_climate`](../custom_components/ir_climate). The Kelon168 frame logic there was
ported from the work stored here and checked against it.

## Generation 1: local Tuya IR blaster (June 2026)

[`tuya-local/`](tuya-local/) is the original release of this project (commit `5335416`), made for a
Tuya Wi-Fi IR blaster with local control. It was published in the
[Home Assistant community post](https://community.home-assistant.io/t/control-kelon-electra-tadiran-ac-with-tuya-ir-blaster-fully-reverse-engineered-kelon168-protocol/1012947).

| File | What it is |
|------|------------|
| `kelon168.py` | Python generator for the Kelon168 IR frames, with self tests |
| `climate_template_kelon168.yaml` | Climate entity built with `hass-template-climate` |
| `KELON168_README.md` | Protocol specification as it was first written |
| `ORIGINAL_REPO_README.md` | The repository README at that time |

## Generation 2: Broadlink RM4 mini with a Jinja script (running until December 2026)

[`rm4-mini/`](rm4-mini/) is a backup of the Home Assistant configuration that drove the bedroom
Tadiran (Kelon168) air conditioner after the move to a Broadlink RM4 mini (`remote.rm4m`). It was read
from Home Assistant on 2026-12-06 and changes nothing there.

| File | What it is |
|------|------------|
| `script_bedroom_ac_ir_send.yaml` | Jinja script that builds the Kelon168 frame and sends it through `remote.rm4m` |
| `climate_template.yaml` | The old climate entity wrapper (`climate_template`) |
| `automations.yaml` | Four automations: three drive the first generation's learned Tuya buttons (off), one is the I Feel resend |
| `helpers.yaml` | Helpers the entity used |
| `HA_BACKUP_NOTES.md` | Notes on both generations and the frame table as the script generates it |

Entity names, devices and storage ids in these files are those of one household; adapt them before use.

## Generation 3: the integration

Blaster independent: it builds the frames in Python and sends them through any Home Assistant
infrared emitter entity. See the [README](../README.md).
