---
name: dovie-android-control
description: Control Dovie's Galaxy S25 Ultra with ADB or scrcpy, or transfer files over Termux SSH, when Dovie requests a phone operation.
---

# Dovie's Android phone

The phone's Tailscale MagicDNS name is `galaxy-s25u.barn-chameleon.ts.net`. Use the computer where Dovie wants ADB or scrcpy to run.

Run `~/repos/homelab-infra/services/android-remote/phone-doctor --prefer-adb --json`
before phone work and after a network change. Use its exact `adb_serial` if it
reports `transport: adb`. If the task only needs a file copied, use Termux SSH
when the probe reports SSH is reachable, including when Shizuku is stopped.

## Stage an APK update

On the Kubuntu desktop, run `~/repos/phone/scripts/stage-apk /path/to/signed.apk`
when dropping off an APK for Dovie to install. It copies over Termux SSH into
**Downloads → App Updates** and posts a tap-to-install notification if an
earlier build of the same package is installed. Report the returned build
numbers and notification status. Use `--dry-run` to check eligibility only.
If Dovie asks you to install an APK directly, use a verified Android shell
through ADB or running Shizuku and check the installed version afterward.

## Copy other files to Downloads

Use the enrolled SSH profile with
`ssh -F ~/.config/homelab/android-remote/ssh_config -T galaxy-dictation`. The
profile resolves to the full MagicDNS name and checks the pinned host key.
With Termux shared-storage access, stream the file into a temporary file in
`/storage/emulated/0/Download/`, compare its SHA-256 with the desktop copy, and
rename it to the requested filename after it matches. Use a new filename for
each build or verify an existing copy before replacing it. This works over
cellular. Report the file as copied once verified.

## Connect ADB manually when discovery cannot proceed

1. Ask Dovie to enable Android **Wireless debugging** and give the current connection port shown on that screen. If pairing is needed, ask for the separate port from **Pair device with pairing code**. Have Dovie enter the temporary code interactively in `adb pair <host>:<pairing-port>`. Pairing and connection ports can change.
2. Try `adb connect <host>:<connection-port>` using the full MagicDNS name unless Dovie supplies another verified address. Tailscale reachability alone does not prove Android's Wireless debugging listener is reachable. If the port fails, recheck the displayed port and Wireless debugging state. Android's documented same-Wi-Fi pairing path is a fallback if the tailnet path fails.
3. Check `adb devices -l` and confirm the exact connected serial before running device commands. Use `adb -s <serial> …` or `scrcpy --serial <serial>` so another attached device cannot receive the action.

Keep the pairing code, ADB keys, captures, and device output out of tracked files. Use only the phone actions Dovie requested.

[Android Wireless debugging](https://developer.android.com/tools/adb#connect-to-a-device-over-wi-fi)
