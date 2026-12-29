# Kubuntu from scratch

For a new desktop, install Kubuntu first, then run the desktop bootstrap
once from the installed account. The December 2026 workstation USB automates
the handoff between these steps. **You still go through the installer.**

## Choose the media

| What you have | What to do |
| --- | --- |
| Boot menu includes **Kubuntu - Workstation setup** | Select that entry. The custom 26.04.1 image carries the desktop profile and first-login launcher. |
| Standard Kubuntu installer or **Try or Install Kubuntu** | Install normally, then use the manual bootstrap below. |
| FAT32 drive labeled **DOTBOOT** | This is a [first-login kit](../README.md#bootstrap-usb). You still need a bootable OS installer. |

To start over without a custom image, download the [Kubuntu ISO](https://kubuntu.org/getkubuntu/),
[verify the download](https://ubuntu.com/tutorials/how-to-verify-ubuntu) and
write the image with a USB image writer. Back up the stick first and check
its model and size. Writing the image replaces the contents. Copying the ISO
as a file onto a plain FAT32 stick does not make it bootable.

Keep a separate DOTBOOT stick if you want a local repository copy.
`dotfiles bootstrap-media create` formats a drive for first login.
Neither `create` nor `refresh` builds or updates a bootable Kubuntu image.
The custom image was a one-off build outside this repository.

## Install on the new machine

1. Pick a unique hostname before setup. Check local DNS, Tailscale and
   [registered devices](../devices/). A replacement PC that will coexist
   with the old one needs its own identity.
2. Boot the USB in UEFI mode (F11 on MSI). Choose the workstation entry if
   present, then **Install Kubuntu**. The custom image can boot offline.
   Connect Ethernet before first login for packages and sign-ins.
3. Confirm language, location and keyboard. The custom image skips optional
   package selection. It still asks for disk layout, account and confirmation.
4. Check the target by **model and capacity**. Only use **Erase disk** for
   a whole drive you intend to wipe. For a new, dedicated desktop SSD, use
   **ext4** and **Swap to file**. If you see unexpected partitions, stop.
5. Decide on encryption before installing. Passphrase encryption protects
   data at rest and requires unlocking at boot. For remote recovery, plan
   how to unlock it after a power outage. If using a remote console, test
   video and keyboard access before relying on it.
6. Create the regular user, enter the chosen hostname and use password
   login so KDE Wallet can unlock. Review the disk changes, install and
   remove the USB when prompted. Boot from the SSD.

## First login

On the custom image, the installer copies the verified bundle and scripts
to `/opt/dotboot`. The first user (UID 1000) should see **Workstation Setup**
in Konsole. Let it finish before starting another copy. It checks the
bundle, installs prerequisites, restores the checkout and tries to
fast-forward to public `master`. The bundled commit is the fallback when
GitHub is unreachable. Package downloads and account authorization still
require connectivity. Expect sudo and account prompts.

If KDE Wallet is locked, interactive desktop setup opens KWalletManager
when available. Unlock `kdewallet` there and setup resumes automatically
within a few seconds. If setup exits immediately on older media or times
out after ten minutes, unlock the wallet and rerun the launcher below.

If the window closes or setup fails, reconnect and launch **Workstation
Setup** from the application menu, or run:

```bash
bash /opt/dotboot/setup.sh
```

The launcher retries at login until it records success in
`~/.local/state/dotfiles/workstation-setup.done`. If the script is missing,
use the manual path. There is no need to reinstall Kubuntu.

### Manual bootstrap

For a fresh account with internet and no checkout, open Konsole and run:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates git python3
mkdir -p ~/repos
git clone https://github.com/DovieW/dotfiles ~/repos/dotfiles
```

With an existing checkout, skip the clone and inspect any local edits
before updating. For a **new desktop** run:

```bash
~/repos/dotfiles/bin/dotfiles bootstrap --profile kubuntu-desktop --device-state new
```

For a reinstall of a registered desktop, omit `--device-state new` to
allow automatic recognition. Use `kubuntu-laptop` for a laptop. If using
a separate DOTBOOT kit instead, follow its `START-HERE.txt` and select the
appropriate profile. Run only one bootstrap at a time.

## Finish and verify

- On failure, check `~/.local/state/dotfiles/bootstrap-support.txt` if
  present. Correct the failed prerequisite and resume the same workflow.
- A new device receives a baseline. Follow [Finalize this computer](finalize-computer.md)
  for hardware review and registration. Keep credentials off the USB and
  out of Git.
- Reboot without the USB. Check networking, desktop login, wallet unlock,
  displays and remote access. Verify the actual Tailscale MagicDNS name
  before configuring automated connections.

## Next installer build

The current USB was tested through offline UEFI startup and staging to a
temporary directory. Those checks do not prove a complete installation.
For the next iteration:

- [ ] Track a reproducible bootable image builder separately from DOTBOOT.
  Verify the upstream ISO, bundle a clean pushed commit and verify USB readback.
- [ ] Preselect locale, timezone, keyboard, profile and disk layout. Show
  one review of the physical target, hostname and encryption choice before
  writing. Collect credentials interactively. Stop on ambiguous disk matches.
- [ ] Test a complete offline install in a disposable UEFI VM, remove the
  virtual USB, then test first login, network recovery and a second login
  without duplicate provisioning.

## Before leaving a desktop unattended

The December 2026 install reached SSH, then stalled at KDE Wallet before
the normal desktop settings applied. Later the host went offline with no
HDMI signal and low standby power. The system journal later confirmed suspend and resume.
JetKVM was online but had no saved wake target. Treat the following as
separate checks, even after SSH succeeds.

1. Run the current desktop bootstrap. It masks system sleep before package
   installation and checks again on resume. This also disables manual suspend
   and hibernation on desktops. Display blanking and locking can still work.
   Laptop battery and lid policy remain separate. For older media, run in Konsole
   before waiting on sign-ins or long downloads

   ```bash
   sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target
   systemctl show --property=LoadState --value sleep.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target
   ```

   Expect five masked states. Run the desktop doctor after setup. If a machine
   disappears, inspect the system journal for suspend and resume entries after
   recovery. A blank screen alone does not diagnose sleep.
2. Save a copy of `~/.local/state/dotfiles/wake-inventory.json` on another
   trusted computer. Keep MACs, DHCP reservations, Tailscale names, KVM and
   plug mappings private. Confirm the connected physical Ethernet interface
   with `ip -br link` and check `sudo ethtool INTERFACE`. Unknown wake status
   needs verification. Look for magic packet support and an active g flag.
   If the current and permanent addresses differ, investigate before relying
   on either. In JetKVM choose Wake on LAN → Add New Device and save the
   desktop's wired MAC. The KVM and Wi-Fi adapters have different addresses.
3. Check firmware AC recovery and PCIe wake. Test USB wake separately if
   relying on the virtual keyboard. Firmware flags alone do not verify wake.
   With someone present and no active writes, test wake after a clean shutdown
   if supported. Keep a physical fallback until tested.
4. From the laptop on another connection, verify SSH using full MagicDNS and
   open JetKVM directly over Tailscale. Verify video and typing, then repeat
   after the idle timeout. A temporary tunnel via the old PC fails when that
   PC goes away. If shortcuts fire, release the modifiers listed under Keys.
5. Verify the plug's power restoration policy separately from BIOS recovery.
   Check visibility in Home Assistant without toggling power. Never power-cycle
   a running machine to test it. Test recovery with saved work and local help.
6. On older media, unexpected Homebrew confirmation or an Ansible become
   timeout can interrupt setup. Once the previous run exits, retry with

   ```bash
   ANSIBLE_BECOME_ASK_PASS=true HOMEBREW_NO_ASK=1 bash /opt/dotboot/setup.sh
   ```

   Finish wallet and account authorization. Check the completion marker and
   verify remote access after a clean reboot before retiring the old PC.

## JetKVM on Kubuntu

Connect JetKVM over USB and enable OS Services before first login.
Both x86-64 Kubuntu profiles check for the OS Services USB interface during
remote support setup and again during profile application. When present,
the graphical session installs [IP-KVM OS Services](https://jetkvm.com/docs/using-jetkvm/os-services)
from the pinned Linux AppImage on first setup. When connecting later, use
the matching desktop or laptop profile from Plasma. For example, run
`bin/dotfiles apply --profile kubuntu-desktop --tags jetkvm` separately.
The installer runs as the signed-in user. Later updates come from the paired KVM.
Keep identities and pairing decisions out of the shared profile.

Enable **Settings → OS Services** in JetKVM. Accept the workstation's USB
and screen capture prompts. Compare the full fingerprint on both sides
before allowing the KVM. If the dialog is missing, follow the
[Linux permission and pairing instructions](https://github.com/jetkvm/os-services/blob/v0.4.7/docs/install.md).
After joining the capture group, sign out and back in when work is saved.
Confirm `systemctl --user is-active ipkvm-os-services` and check the video
indicator. HDMI remains available at boot. Verify terminal, clipboard and
file transfer with disposable data.

### One lock screen at the desk and over JetKVM

The workstation manifest opts into `jetkvm_mirror`. Apply from the desktop
with `bin/dotfiles apply --profile kubuntu-desktop --tags jetkvm-mirror`.
The graphical user service checks live KDE replication on login, when
KWin rewrites its output settings, on lock changes and every two minutes
to catch missed events. The saved settings can report mirroring while
Wayland exposes overlapping screens with separate password fields.

The helper reads the monitor names from EDID on each check. With just the
primary Gigabyte M32U and either `JetKVM v1` or `JetKVM Guest` active, it
uses KDE's mirror command. The same KVM can report either name as its
display profile changes.
It preserves resolution, refresh rate and scaling. It never enables a
disabled output. If the desk display is off, a sole JetKVM stays usable.
Recheck the names when replacing hardware. To use an extended layout,
stop `dot-jetkvm-mirror.service` first and change the workstation policy
before the next apply.

Run `~/.local/bin/dot-jetkvm-mirror --check` inside Plasma. Expect
`mirrored` with both outputs enabled. Confirm one logical output with
`wayland-info`, then verify video on JetKVM and normal password entry
on the physical monitor. Test after reconnecting HDMI. The service never
reads keystrokes, submits a password or unlocks the session.
