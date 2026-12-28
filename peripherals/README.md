# Peripherals

Run `python3 peripherals/inspect_devices.py` from the checkout on either
Kubuntu machine. It reads Linux HID identifiers and compares the G502
with [its baseline](g502.json) using the desktop profile's existing
`ratbagctl`. No extra service, vendor suite, or login script is needed.
A missing ratbag tool leaves detection available. An empty `detected` list
means no matching HID endpoint. Paired devices can remain registered asleep.

[devices.json](devices.json) lists bus, vendor and product IDs in hex.
Bus 0003 is USB and 0005 is Bluetooth. The LIGHTSPEED receiver (046d:c539)
and Keychron Link (3434:d030) alone cannot identify a paired peripheral.

## Mouse

The desktop exposed 046d:407f, matching the installed libratbag G502 Hero
Wireless definition. Keep the reported G604 separate until detected.
Use `ratbagctl list` and `ratbagctl "Logitech G502" info` locally.
The first scan reported profile 1 as both active and disabled. Direct
profile queries consistently returned 1600 DPI at 1000 Hz. Profile 0's
900 DPI is a different setting. The baseline uses zero-based button indices.
Button 8 returned unknown and is excluded from comparison. This partial
snapshot cannot restore all onboard profiles. Before changing anything,
verify the active slot and physical button in use, record its old value,
then check the single change and its reversal with the same profile query.

## Keychron Q3 HE

USB 3434:0b30 matches the [ANSI encoder firmware target](https://github.com/Keychron/qmk_firmware/tree/hall_effect_playground/keyboards/keychron/q3_he/ansi_encoder).
For actuation, rapid trigger and layer settings use [Keychron Launcher](https://launcher.keychron.com/)
in wired mode with a compatible Chromium browser. The desktop's raw HID
configuration interface was root-only during inspection. Before granting
access, scope a managed udev rule to that interface and the active local
session. Avoid world-writable HID rules. Save the current layout and
record Hall effect settings separately before tuning. Keep factory
calibration intact. A standard mechanical Q3 build is incompatible.

## ZSA Voyager

The [wired Voyager](https://github.com/zsa/qmk_firmware/blob/firmware25/keyboards/zsa/voyager/keyboard.json)
is pending physical verification. Start from the current [Oryx](https://configure.zsa.io/)
layout, save its source and record the matching ZSA QMK revision before
customizing. Keep a known-good firmware image locally. Follow the
[Linux flashing guide](https://www.zsa.io/voyager/getting-started) when
ready to test. Verify both halves and every layer after flashing.

## Syntax

The [Syntax configurator](https://keyboard.syntax.fm/?demo) targets the
[W909 protocol](https://keyboard.syntax.fm/w909-protocol.js). Confirm the
actual pad over USB before adopting this candidate. Its 4101 wireless
receiver is read-only in the configurator. Record key, dial and joystick
assignments over cable before editing. Do not assume QMK compatibility.

## Keeping history

Add reviewed device settings or keymap source here with the model, variant,
tool version and rollback steps. Keep raw exports, macros containing private
text, serial numbers, pairing data and firmware binaries outside the checkout.
Re-run the inspection after reconnecting and compare on the other computer.
