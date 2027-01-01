# Troubleshooting

## Bitwarden is unavailable

Run `bw status`. If it reports unauthenticated, run `bw login` once. Do not add
`BW_SESSION` to `.bashrc`, `.zshrc`, an env file, or this repository.

If this is the first machine and the bootstrap Secure Note does not exist, run:

```bash
dotfiles secrets initialize --draft ~/.config/dotfiles/bootstrap-draft.json
```

Initialization refuses to overwrite an existing note.

## GitHub registration is pending

Install GitHub CLI, authorize both SSH key-management scopes, and rerun:

```bash
gh auth login -h github.com -p ssh -w \
  -s admin:public_key,admin:ssh_signing_key
```

```bash
dotfiles secrets sync --profile PROFILE
```

The public key remains safely stored even if registration could not run.

## Homebrew is missing

Ansible stops before attempting Brew-owned packages and links no partial
package state. Install Homebrew from its official installer and rerun apply.

## Segoe UI Variable is skipped

Mount a Windows installation containing `Windows/Fonts/SegUIVar.ttf`, then run
`scripts/provision-segoe`. The font is copied to the user font directory and is
never stored in Git.

## KDE or Plasma is wrong

List backups under `~/.local/state/dotfiles/backups`, then run:

```bash
dotfiles rollback RUN_ID
```

### KDE apply asks about different settings

Interactive apply shows this computer's settings alongside the dotfiles
settings before doing package upgrades. Choose **Keep** to remember local
preferences, **Use** to apply the shared preferences, or **Skip** to leave that
file for a later run. Routine KDE bookkeeping does not trigger a review.
Non-interactive apply preserves local preferences and warns rather than
stopping the other updates.

To inspect changes or intentionally share a local preference:

```bash
dotfiles diff kde
dotfiles capture kde --only NAME
```

Use `dotfiles apply --profile kubuntu-laptop --force-kde` only when the committed
repository copy should intentionally replace the live file. The replaced file
is backed up for rollback.

Log out and back in after restoring panel or shortcut configuration. Portable
setup never replaces KScreen topology. Repair the Kubuntu laptop's separately
managed internal-display policy without touching geometry:

```bash
dotfiles apply --profile kubuntu-laptop --tags display
dotfiles doctor --profile kubuntu-laptop
```

The display action identifies the built-in Samsung OLED by EDID, temporarily
mounts the `Windows-SSD` volume read-only when necessary, copies Lenovo's
factory ICC profile, and unmounts a volume it mounted itself. If Windows is
unavailable, the action reports a clear skip rather than installing a generic
or incorrect profile. Adaptive Sync is intentionally disabled: fixed 120 Hz
prevents uneven pointer motion in fullscreen Chromium and Electron windows.

### A taskbar profile does not match its description

Inspect the selected and live state:

```bash
dotfiles panel status
dotfiles diff kde
```

Use `dotfiles panel use windows-classic` to rebuild the baseline. The named profile
is authoritative: switching reconstructs its exact widget order, prints a
rollback ID, and leaves Plasma-generated containment IDs host-local.

### Teams does not offer Remmina as a shareable window

Older Teams for Linux packages force `--ozone-platform=x11` in their desktop
launcher. In a Wayland session, that capture path only lists X11 windows and
cannot see native Wayland windows such as Remmina. Dotfiles overrides the menu
launcher with `--ozone-platform=wayland` to request native Wayland explicitly.
This launcher requires a Wayland desktop session.

```bash
dotfiles apply --profile kubuntu-laptop --tags teams
```

After saving message drafts and ending any call, fully quit Teams from its tray
and reopen it from the application menu. Applying this configuration never
restarts Teams. Select the desired window in KDE's screen-sharing picker and
confirm the result with a meeting participant. If native Wayland has rendering
or window-management problems, fully quit and temporarily run
`teams-for-linux --ozone-platform=x11`.

### A downloaded `.rdp` file does not open

Repair the client, MIME database, desktop entry, and default association:

```bash
dotfiles apply --profile kubuntu-laptop --tags rdp
dotfiles doctor --profile kubuntu-laptop
```

For a desktop use `--profile kubuntu-desktop`. Both profiles install
Reminenow for ordinary RDP files, saved profiles and portal downloads. The
initial build needs SSH access to the private Reminenow repository. Check
`~/.local/bin/reminenow --doctor --json` and `scripts/install-reminenow --check`.
Reapply preserves local builds and active sessions. Reopen after disconnecting
if the audit reports stale code.

Automatic OK on the familiar Work logon notice requires a private visual
reference for the display scale. To opt in, keep a trusted copy of the matching
`~/.config/reminenow/logon.notice` at `~/.config/dotfiles/reminenow-logon.notice`
(26,624 bytes, mode 600). Keep both files out of Git. Running
`scripts/install-reminenow --ensure` restores a missing reference and leaves
existing ones alone. A new Work connection reads it at startup. Remove both
files to disable automatic acknowledgment.

Both `application/x-rdp` and `application/x-remmina` should resolve to
`io.github.doview.dotfiles.rdp.desktop`. Stock Remmina is a manual emergency
backup only. Dotfiles does not require or reinstall it.

If Chrome downloads the file but does not open it, use Ctrl+J to open the
download manually. File associations alone cannot make Chrome start a client.
Restore the trusted private policy from a configured computer's
`/etc/opt/chrome/policies/managed/dotfiles-rdp-auto-open.json` to
`~/.config/dotfiles/rdp-auto-open.json` (mode 0600), then run the RDP
apply above with Ansible. Keep this file outside Git. The role accepts
only `rdp` for a single exact HTTPS portal on port 443. Check
`AutoOpenAllowedForURLs` and `AutoOpenFileTypes` at `chrome://policy`.
Reload policies there if needed. Only new downloads trigger automatic opening.

Only portal downloads with a gateway token use the temporary Work profile.
For a manual launch use `reminenow --f5` with a fresh download.

For Work launches, the managed Reminenow helper queries KScreen for the primary
display's current physical canvas and Plasma scale. It has Windows render at
that same desktop scale while selecting FreeRDP's closest supported 100%, 140%,
or 180% device bucket. This follows monitor and scaling changes without another
`dotfiles apply` and keeps text pixel-sharp. If KScreen is unavailable, it falls back
to the managed laptop's 2880×1800 canvas at 175% scale. The launcher deliberately
relies on profile `viewmode=4`
rather than passing Remmina's `--enable-fullscreen` flag: that flag makes GTK
replace the custom canvas with its approximately 1644×1028 logical surface,
which looks correctly sized but fuzzy when stretched over the physical panel.
Dynamic resolution remains disabled.

The ephemeral profile starts with keyboard grabbing enabled, so ordinary
desktop shortcuts are sent to remote Windows; tapping Right Control releases
or restores the grab. The fullscreen toolbar is disabled completely, including
its edge-hover activation area. Managed Right Control shortcuts use `V` to send
the local clipboard as keystrokes, `M` to minimize Reminenow, and `F9` to toggle
view-only mode. Standard bidirectional RDP clipboard redirection is also
enabled; the keystroke command remains available as a fallback for targets or
fields where clipboard redirection does not work.
Remote Windows audio plays through the local default output, and the local
default microphone is redirected through PipeWire's PulseAudio-compatible
interface. The remote server or gateway may still reject either virtual
channel as a matter of policy.
Closing a window containing multiple connections does not show an additional
confirmation prompt.
Right Control+F12 saves a local screenshot and also places the image on the
local clipboard for immediate pasting.

The generated profile selects Remmina's Best quality preset, and dotfiles
manages that preset with FreeRDP's font-smoothing flag enabled. If remote text
looks jagged after an update, reconnect the RDP session and verify that
`rdp_quality_9=80` remains in `~/.config/reminenow/remmina.pref`.

F5 launch tokens are short-lived and may be single-use. If a launch was
interrupted or used for diagnostics, download a fresh `.rdp` file before
retrying.

## The lock screen is blank, stock, or still shows media

Preview the managed package without actually locking:

```bash
dotfiles lockscreen preview
```

Then restore its package, wallpaper, and correct `[Greeter][LnF]` setting:

```bash
dotfiles apply --profile kubuntu-laptop --tags lockscreen
dotfiles doctor --profile kubuntu-laptop
```

The custom QML omits media controls entirely. KDE's stock fallback also reads
`showMediaControls=false` from the `LnF` subgroup; placing the key directly
under `[Greeter]` has no effect. Use `dotfiles lockscreen stock` to select KDE's
complete stock shell while diagnosing a Plasma compatibility problem.

The password field should appear immediately and stay visible after inactivity,
pointer movement, and Escape. Escape clears input and cancels a queued retry;
KDE may also turn off the display. On wake, the field is ready again.

After a rejected password, the shared controller clears the rejected secret
and restarts authentication after at least three seconds (longer if PAM requests
it). The field remains editable during that interval. Pressing Enter queues the
new password in memory and submits it once the new PAM prompt arrives; repeated
Enter presses and additional displays cannot duplicate that response. The
queued secret is cleared on Escape, suspension, failure, or success and is never
written to disk. If the field still hides or loses synchronization, reapply the
`lockscreen` tag. A persistent authentication delay then needs investigation of
PAM and greeter logs rather than a reduction in authentication protections.

## Closing the lid or a suspend behaves unexpectedly

The managed policy ignores lid closure and disables automatic suspend for AC,
battery, and low-battery profiles. It preserves manual Sleep and the physical
power button. While closed, the managed user service selects power-saver to
reduce heat and power draw; it restores the appropriate AC or battery profile
and explicitly asks PowerDevil to wake the display when the lid opens. Apply
the live PowerDevil policy, lid controller, and system fallback:

```bash
dotfiles apply --profile kubuntu-laptop --tags kde
```

On the IdeaPad, a short power-button press can keep the laptop awake after a
closed-lid resume when Linux records an event from the ACPI power-button
device. This starts a fresh five-hour closed-lid timeout. Other closed-lid
resumes still return to sleep. The decision is logged by
`journalctl -u dot-sleep-safety.service`.

To repair only the event-driven lid controller without replacing KDE state or
requiring administrator access:

```bash
dotfiles apply --profile kubuntu-laptop --tags power
```

Verify both no-sleep behavior and the current lid-aware power choice with:

```bash
dotfiles doctor --profile kubuntu-laptop
```

On the finalized IdeaPad, `dotfiles doctor` also verifies the system sleep-safety
service and the locally generated hibernation resume configuration. Closing the
lid does not immediately suspend. Five continuous closed hours trigger a suspend request,
and every suspend attempts hibernation after fifteen hours. If the machine
resumes earlier while still closed (including when the charger is plugged in),
it returns to suspend unless a confirmed power-button wake resets the budget.
After three sleep attempts shorter than a minute, the controller waits five
minutes before retrying. Opening the lid cancels retries. Failed hibernation
falls back to suspend.

Separately, while closed, a CPU package reading of at least 100°C sustained
for a minute requests normal poweroff. Unsaved work may be lost. Cooling,
missing samples, sleep transitions or opening the lid reset the countdown.
The guard requires responsive userspace. Shut down before packing the laptop.
Inspect with `/usr/local/libexec/dotfiles/dot-sleep-safety status` and
`journalctl -u dot-sleep-safety`. See [design notes](ideapad-suspend.md).

APT keeps versioned NVIDIA firmware during automatic cleanup. After reboot,
compare `cat /sys/module/nvidia/version` and `dpkg -l 'nvidia-firmware-*'`.
Review obsolete versions manually, keeping firmware for loaded and installed
drivers. Reboot after driver upgrades before relying on sleep.

After the hibernation configuration changes, reboot before trusting transport
safety. Then run:

```bash
dotfiles doctor --profile kubuntu-laptop
```

Physically verify one hibernate/resume cycle before relying on it. Opening the
lid before waking gives a normal resume.
Bitwarden uses Linux protected secret memory (`memfd_secret`), which disables
hibernation while that memory is active even with correctly configured swap
and resume parameters. Keep its memory protection enabled; suspend remains
available. A failed hibernation deadline returns to suspend and starts a new
deadline.
The hibernation image is written to this laptop's unencrypted swapfile.

Use the **Hibernate** application launcher or `dot-sleep-check hibernate`
for manual hibernation. Ubuntu restricts hibernation for desktop clients.
The launcher requests the managed system service, which may require local
administrator authorization. The fifteen-hour timer uses the same service
automatically. Ordinary suspend leaves Bitwarden running.

Save vault edits first. If Bitwarden Desktop is running, the service requests
Exit through its tray menu, waits up to ten seconds and force-stops remaining
matching processes. This can lose unsaved edits and interrupt SSH signing.
After resume or failure, it relaunches Bitwarden only if previously open.
The vault may need unlocking. The service never stores a vault password.

Use `dot-sleep-check prepare-hibernate` to exercise the same exit and relaunch
cycle without sleeping. Check `journalctl -u dot-managed-hibernate@check.service`
or `journalctl -u dot-managed-hibernate@request.service` for results.
Hibernation may show as disabled again after Bitwarden reopens.
Physically test resume on a ventilated desk after saving work and accepting
the unencrypted image risk. Never boot another OS against a hibernated volume.

Run `dot-sleep-check status` to check NVIDIA versions without waking the GPU.
A nonzero mismatch blocks normal systemd sleep and hibernation, even on the
five-hour timer. The computer can stay awake. Keep it ventilated, finish the
update, save work and reboot. Inspect `journalctl -u dot-nvidia-guard.service
-u dot-nvidia-alert.service`. The package monitor checks dpkg status changes.
A missing probe alone does not veto sleep. Direct kernel sleep requests
bypass systemd. Reapply with `dotfiles apply --profile kubuntu-laptop --tags sleep_guard`.

### IdeaPad Pro 5 16IAH10 ACPI errors after waking

On the finalized `dovie-ideapad-linux` (firmware PZCN55WW), waking from
`s2idle` can print a long stream of `AE_NOT_FOUND` errors for
`EC0._Q37.PNOT` and `EC0._Q38.PNOT`. These occurred with both the 7.0.0-30
and 7.0.0-31 Ubuntu kernels in September 2026. On later wakes, all five
`PNP0C0B` ACPI fan devices also reported `failed to resume: error -19`;
reading their thermal cooling state after wake returned `No such device`.
This establishes a broken ACPI fan *interface*, not whether the physical fans
are stopped. Check fan operation and temperatures in person before relying on
another suspend. A normal reboot is the recovery path if cooling is suspect.

Collect the evidence before rebooting:

```bash
journalctl -k -b --no-pager | rg 'PM: suspend|ACPI BIOS Error|acpi-fan.*failed to resume'
sensors
for device in /sys/class/thermal/cooling_device*; do
  [ "$(cat "$device/type")" = Fan ] || continue
  printf '%s: ' "$device"
  cat "$device/cur_state"
done
```

Lenovo's published PZCN55WW BIOS is already installed and `fwupdmgr`
reported no update on September 23, 2026. A Linux fix for fan wake on the
*different* Yoga Slim 15ILL9 added the Microsoft LPS0 Function 9 notification
in kernel 6.19; do not transplant its model-specific EC calls here. Avoid
`acpi=off`, ACPI event masking, or reducing console log level as a purported
fan fix. A future firmware or kernel change needs an attended suspend/resume
test with fan and thermal checks before this incident can be marked resolved.
See [Lenovo's BIOS release page](https://support.lenovo.com/et/sk/downloads/ds572743-bios-update-for-windows-11-64-bit-ideapad-pro-5-16iah10)
and the [upstream kernel patch](https://lists.openwall.net/linux-kernel/2026/02/28/814).

## Volume percentage sticks with keys, slider, and touchpad gestures

If all three controls stick, check the shared audio state before changing the
gesture configuration. On November 12, 2026, with PipeWire 1.6.2 and Buds3,
direct volume writes worked but volume-change notifications stopped arriving.
Plasma kept displaying an old value and repeated volume-up commands wrote the
same 20% value; volume-down wrote 0%.

First identify the active output and record its volume and mute state:

```bash
wpctl status
pactl get-default-sink
pactl get-sink-volume @DEFAULT_SINK@
pactl get-sink-mute @DEFAULT_SINK@
```

Run `pactl subscribe` in another terminal. Adjust the output to a comfortable
level with `pactl set-sink-volume @DEFAULT_SINK@ 10%`, then check the reported
value again. Normally, changing the volume produces a `change` event on the
sink. In this incident, subscription output contained client creation/removal
events but no sink changes, even though fresh volume queries reflected the
writes. A successful direct write alone therefore did not establish that the
desktop controls worked.

For this failure pattern, restart the user audio stack:

```bash
systemctl --user restart pipewire.service pipewire-pulse.service wireplumber.service
```

This briefly interrupts audio; an application may need playback restarted.
Confirm the intended output is still selected, then verify repeated volume-up
and volume-down operations change both the percentage and the sound. Check
mute separately: reaching 0% through KDE can mute the output, and a direct
volume write may leave it muted. Restore the recorded volume/mute state or a
level chosen by the user.

Restarting Plasma/KDED, reloading its audio shortcut module, and restarting
PipeWire-Pulse or WirePlumber individually did not resolve the observed case.
Restarting the full stack restored sink-change events and successive keyboard
shortcut adjustments of 10% → 20% → 30% → 20%. The Buds3 remained selected and
were left unmuted at 10%. Physical swipe/slider operation and audible response
still required user confirmation. The underlying cause of the missing
notifications was not isolated; no persistent audio configuration was changed.

## Custom touchpad gestures fail or destabilize KWin

Check the managed build, configuration, and live effect:

```bash
dotfiles gestures status
```

For an ordinary configuration problem, restore the tracked YAML and reload it:

```bash
dotfiles apply --profile kubuntu-laptop --tags gestures
dotfiles gestures reload
```

The gesture-only apply path manages only InputActions and its KWin enable flag.
Unrelated KDE settings drift does not block it.

For immediate recovery, hold Backspace, Space, and Enter together for two
seconds, or disable the KWin effect:

```bash
dotfiles gestures disable
```

That command deliberately changes the live `kwinrc`, so KDE drift is expected
until `dotfiles gestures enable` or the gesture profile is reapplied. If KWin itself
was just upgraded, log out and back in before re-enabling the plugin; it is
compiled against the installed KWin version and cannot safely replace a shared
library already loaded by the running compositor.

## The touchpad intermittently ignores motion

Check for libinput's jump detector:

```bash
journalctl --user -b | grep "Touch jump detected and discarded"
dotfiles doctor --profile kubuntu-laptop
```

The CIRQ1080 touchpad can deliver regular I2C reports in a burst. libinput
1.31.1 may normalize the short arrival interval into an impossible movement
and discard it, which feels like a missed touch or a brief stop. The Kubuntu
profile installs a quirk scoped to the Lenovo 83JM and exact touchpad identity:

```bash
dotfiles apply --profile kubuntu-laptop --tags touchpad
```

Log out and back in after applying because KWin creates its libinput context at
session startup. The workaround disables jump detection; it does not alter the
tracked flat pointer profile or the intentionally low scroll factor. If the
cursor begins making visible jumps, restore the previous behavior by removing
`/etc/libinput/local-overrides.quirks`, then log out and back in. Remove the
tracked workaround once the fix for upstream libinput issue #1297 ships in
Ubuntu.

## A graphical Git client cannot find the private signing key

If Bitwarden stays on its loading screen or Git authentication hangs, check
the desktop wallet first, on the affected computer:

```bash
dot-desktop-wallet
```

This reads only Secret Service's lock state and has a short timeout. If it
reports a locked wallet, open **KWalletManager**, open **kdewallet**, and unlock
it. Retry Bitwarden after unlocking; if its loading screen persists, quit it
from the tray and reopen it. Do not delete the wallet or reset Bitwarden.

A normal SDDM password login can unlock `kdewallet` through `pam_kwallet5`
when its password matches the login password. Automatic login (including a
one-time remote-recovery login) cannot do that because it supplies no password.
Logging into an already running remote desktop does not change that. Use a
normal password login, or unlock the wallet manually in that session.

The Kubuntu configuration checks once after graphical login and warns if the
wallet stays locked. `dotfiles doctor` reports the wallet state before querying
Bitwarden or GitHub credentials and skips those queries while it is locked.
GitHub authentication checks also have a timeout. A missing or unresponsive
Secret Service is reported as unknown, rather than as unlocked.

To apply the KDE Wallet provider and guard without applying other desktop settings:

```bash
dotfiles apply --profile kubuntu-desktop --tags wallet
```

Use `kubuntu-laptop` on the laptop. On a machine previously using GNOME
Keyring, restart and sign in with your Linux password, then run
`dot-desktop-wallet` to verify the provider and unlock state. Apps with
credentials stored in the old keyring may ask you to sign in again. The old
encrypted keyring files are retained in `~/.local/share/keyrings`.

Kubuntu deliberately stores only the public device key under `~/.ssh`; the
private key remains in Bitwarden. Confirm Bitwarden Desktop is running,
unlocked, and has its SSH agent enabled. Then verify the managed desktop
environment and restart the affected graphical application completely:

```bash
systemctl --user show-environment | grep SSH_AUTH_SOCK
SSH_AUTH_SOCK="$HOME/.bitwarden-ssh-agent.sock" timeout 5s ssh-add -L
```

The first command should report
`SSH_AUTH_SOCK=$HOME/.bitwarden-ssh-agent.sock`. Existing graphical processes
retain the environment with which they started, so reloading a vault or plugin
is not sufficient after correcting the session agent. The Kubuntu profile
masks Ubuntu's competing `ssh-agent.socket`; `dotfiles doctor` verifies both that
mask and the Bitwarden route. Managed Obsidian launchers additionally set the
socket explicitly, but an Obsidian process that predates the fix must still be
fully quit and reopened once.

Enter the administrator password when prompted. PowerDevil is restarted only
when its managed configuration changes. The systemd-logind fallback is
guaranteed after the next reboot. Verify both layers with `dotfiles doctor`.

## NVIDIA is still using Nouveau

Apply the dynamically recommended Ubuntu desktop driver and reboot:

```bash
dotfiles apply --profile kubuntu-laptop --tags gpu
sudo reboot
```

The role follows the package marked `recommended` by `ubuntu-drivers` and sets
PRIME on-demand. After reboot, verify the loaded driver, PRIME mode, and the
rest of the workstation with `dotfiles doctor --profile kubuntu-laptop`.

On the IdeaPad Pro 5 16IAH10 with PZCN55WW firmware, driver 595.84's optional
`nvidia-powerd` Dynamic Boost daemon crashes while reading SBIOS power data.
The Kubuntu profile disables that daemon to prevent repeated crash reports.
Normal NVIDIA acceleration and runtime D3 battery savings remain enabled. A
future driver or firmware update should be tested before removing the
workaround.

## Apply needs ChatGPT Desktop closed on a headless Remote Control host

`dotfiles apply` prompts before upgrades when ChatGPT Desktop conflicts with the
selected headless Remote Control configuration. Choose automatic close, close
the app yourself and then choose continue, or quit. Automatic close requests
normal termination and verifies that the app exited; if it remains running,
the prompt returns. It does not force-kill the app.

The Codex configuration step checks again, including when resuming Ansible.
It uses the controlling terminal or a KDE dialog when Ansible captures input.
Without either, close ChatGPT manually before retrying from an interactive
terminal. Desktop Remote Control profiles do not require closing ChatGPT.

## Shell startup is slow

Profile Zsh with:

```bash
PROFILE_ZSH_STARTUP=1 zsh -i -c exit
```

## Vite+ is missing or `vp env use` does not persist

Run:

```bash
scripts/install-vite-plus --check
vp env setup --env-only
```

Then open a new shell and run `vp env doctor`. Do not manually add Vite+
installer lines to `.bashrc` or `.zshrc`; dotfiles sources the generated
`$VP_HOME/env` file after shell completion initialization.

Use `mbash` for an intentionally minimal shell and `fullbash` to switch back to
the complete Bash profile. Minimal mode is visibly labeled `[mbash]` and keeps
its prompt static. Full Bash uses a two-line prompt with the current directory,
Git branch when applicable, and the previous command's nonzero exit status.

## Package updates fail before the first APT task

Interactive `dotfiles apply` and `dotfiles update` runs tell Ansible to request its become
password before the play starts. Ansible then supplies that password directly
to each privileged task instead of depending on a terminal-specific sudo
timestamp. Noninteractive runs require passwordless sudo or stop before the
play with an instruction to retry in a terminal.

Ubuntu 26.04 supplies `sudo-rs`, whose PAM prompt wraps the custom token passed
by Ansible. `dotfiles` detects `/usr/lib/cargo/bin/sudo` and selects the repository's
`sudo_rs` become plugin so Ansible recognizes that wrapped prefix. Other Linux
systems continue using Ansible's standard `sudo` plugin.

## Docker is unavailable

Run the profile-specific checks and repair only Docker:

```bash
dotfiles doctor --profile kubuntu-laptop
dotfiles apply --profile kubuntu-laptop --tags docker
```

After the first apply, log out and back in so the new `docker` group membership
reaches the desktop session. Membership in this group grants root-equivalent
control through the Docker daemon; it is intentional for this personal
workstation profile.

In WSL, dotfiles owns a native engine rather than Docker Desktop integration.
If preflight says systemd is unavailable, update WSL, enable systemd in
`/etc/wsl.conf`, and run `wsl --shutdown` from PowerShell. If it detects the
Docker Desktop proxy, disable that distribution under Docker Desktop's WSL
Integration settings, shut WSL down, and retry. Do not keep both engines active.

## Tailscale is installed but offline

Check the managed package, daemon, and enrollment independently:

```bash
dotfiles doctor --profile kubuntu-laptop
systemctl status tailscaled
tailscale status
```

Repair the package and service with
`dotfiles apply --profile kubuntu-laptop --tags tailscale`. A new installation
reports `NeedsLogin` until you run `sudo tailscale up` and authenticate with the
browser URL it prints. Dotfiles intentionally stores neither an auth key nor
Tailscale's machine identity.

On Windows, install the recorded `Tailscale.Tailscale` package through Winget
and sign in using the native application. Do not also run Tailscale inside WSL;
the WSL profiles intentionally omit it and rely on the Windows host network.

## Neovim does not start cleanly

Test the managed configuration without opening the UI:

```bash
dotfiles nvim status --profile kubuntu-laptop
dotfiles doctor --profile kubuntu-laptop
```

The first command loads the locked plugin graph, required modules, mappings,
clipboard option, and Lua Tree-sitter parser in headless mode. Repair the
managed link with `dotfiles apply --profile kubuntu-laptop --tags nvim`. On WSL,
substitute the personal or work profile.

If a plugin update is available, use `dotfiles nvim update --check` before applying
it. Do not run `:Lazy update` as the normal maintenance path: the dotfiles command
tests the candidate away from live editor data and records a rollback ID. If a
promoted release regresses at runtime, use the printed
`dotfiles nvim rollback RUN_ID --profile PROFILE` command.

Language servers and formatters live under Neovim's Mason data directory. Open
`:Mason` to inspect an individual installation and `:LspInfo` to inspect the
current buffer. Kubuntu's native clipboard needs `wl-copy`, while WSL uses
`clip.exe` and PowerShell through its explicit clipboard provider.

## Codex Remote Control is unavailable

Check the managed user service:

```bash
systemctl --user status codex-remote-control.service
codex app-server daemon version
loginctl show-user "$USER" --property=Linger
```

If the standalone CLI or native daemon state is missing, rerun
`dotfiles apply --profile kubuntu-laptop --tags codex`. The profile installs the
verified stable standalone release, removes the obsolete parallel app-server
units, and bootstraps Codex's native daemon with Remote Control enabled.

If remote sessions show an older model catalog after the CLI updates, compare
`appServerVersion` and `managedCodexVersion` in `codex app-server daemon version`.
`dotfiles codex update` and `dotfiles update --apps` now restart a mismatched managed daemon.
They can also replace one legacy unmanaged daemon when it is the sole stale
standalone owner of the exact Codex control socket; otherwise they stop with an
ownership error rather than killing an ambiguous process.

Check the native state with:

```bash
codex app-server daemon version
cat ~/.codex/app-server-daemon/settings.json
```

If Desktop reports that it could not enable Remote Control while the logs say
`409 Remote app server already online`, a legacy raw app-server is competing
with Desktop. Fully close active Codex work, then run:

```bash
dotfiles apply --profile kubuntu-laptop --tags codex
```

The apply intentionally disconnects the obsolete owner once, writes the native
daemon preference, and restores the background connection. Reopen Desktop only
after the apply completes.

### Intermittent Bitwarden logout on Kubuntu 26.04

If the desktop wallet is unlocked but Bitwarden reports an unreadable access
token after a Secret Service error, check [KDE bug 514194](https://bugs.kde.org/show_bug.cgi?id=514194).
An unlocked wallet alone does not verify every credential request. Avoid
repeated logins while the error is active. A logout clears the Bitwarden PIN.

For an affected amd64 desktop or laptop on Ubuntu's 6.24.0-0ubuntu1 packages,
run `scripts/build-kwallet-514194` as your normal user with Docker available.
It downloads rollback packages, builds the Ubuntu source with the
[upstream fix](https://github.com/KDE/kwallet/commit/307db62637ac2ca78ff670d746433be9381a923b)
inside a temporary container, runs the Secret Service tests and previews APT.
Keep an independent local login available and save work before activating.
Check that APT lists only the four wallet packages and no removals.
From the repository root, install the tested packages with

```bash
cache="$HOME/.cache/dotfiles/kwallet-514194"
sudo apt-get --no-remove --mark-auto install "$cache"/patched/*_6.24.0-0ubuntu1+local1_*.deb
```

Use `--mark-auto` only on systems where all four packages were automatic
dependencies. Preserve any manual marks. No repository or package hold is
needed. Prefer a newer Ubuntu package when available. To roll back this
local build while it is installed, preview the following command with
`-s` and confirm only those same four packages would be downgraded.

```bash
sudo apt-get --no-remove --mark-auto --allow-downgrades install "$cache"/rollback/*_6.24.0-0ubuntu1_*.deb
```

After installation or rollback, sign out of Plasma and back in with your
Linux password when convenient to reload all wallet clients. Run
`scripts/desktop-wallet`, unlock Bitwarden, quit it fully and reopen it.
Check that the account is retained and that the SSH agent responds after
unlock. A PIN must be set locally in Bitwarden after any full logout.
