<div align="center">

# dotfiles

### One command. Five environments. A workstation that rebuilds itself.

**Kubuntu · WSL · Windows · Termux**

[![Validate](https://github.com/DovieW/dotfiles/actions/workflows/validate.yml/badge.svg)](https://github.com/DovieW/dotfiles/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-7c3aed.svg)](LICENSE)
[![Shell: Zsh](https://img.shields.io/badge/shell-Zsh-2563eb.svg)](config/shell/zshrc)
[![Driven by Ansible](https://img.shields.io/badge/driven%20by-Ansible-ee0000.svg)](ansible/local.yml)

My reproducible development environment, desktop, tools, and operating-system
preferences—kept portable, inspectable, and pleasant to maintain.

</div>

---

## What this is

This repository turns a fresh machine into *my* machine without requiring a
full declarative operating system. It manages the everyday details that are
otherwise easy to forget: packages, shells, Git, editors, terminals, desktop
behavior, credentials, services, updates, and recovery.

See [peripherals](peripherals/README.md) for Linux input devices and configuration baselines.

The interface is `dotfiles`, a single cross-platform command with an fzf command
palette:

```console
$ dotfiles

  Apply configuration       Reconcile this machine with its profile
  Update everything         Upgrade every managed stable provider
  Save local changes        Review, validate, commit, and push
  Run diagnostics           Explain package, service, and config drift
  Manage repositories       Clone and synchronize private working copies
  More…                     Every supported operation is reachable here
```

You can live in the menu and never memorize a command. Every action remains
available as a scriptable CLI for automation.

## Commands and desktop extensions

`dotfiles` is the provisioning executable. Use `dotfiles install --profile
kubuntu-laptop` for bootstrap, `dotfiles profiles` to see environments,
`dotfiles packages --profile kubuntu-laptop` to inspect the resolved package
list, and `dotfiles sync --profile kubuntu-laptop` for repository sync.
`bootstrap`, `package add` and `repos sync` retain their original arguments.

Interactive Bash and Zsh provide `dot` as a shortcut. Other programs can use
Graphviz's `dot` normally. For a graph from an interactive prompt, use
`command dot`. Legacy scripts may call `~/repos/dotfiles/bin/dot` explicitly.
Only link the canonical command into `~/.local/bin`. Open a fresh shell after
migration. Put optional private shell exports in `~/.config/shell/local.env`
with owner-only permissions, outside this checkout.

[Desktop Mods](docs/desktop-mods.md) supplies the optional graphical tools
and AI Customization. Install via `dotfiles mods install`. The OS profile works
without access to private releases.

## The shape of the system

```mermaid
flowchart LR
    D["dotfiles CLI<br/>+ fzf palette"] --> P{"profile"}
    P --> K["Kubuntu laptop<br/>full runtime support"]
    P --> WP["WSL personal<br/>Ansible"]
    P --> WW["WSL work<br/>Ansible"]
    P --> W["Windows host<br/>PowerShell"]
    P --> T["Termux<br/>Bash adapter"]

    B["Bitwarden<br/>secrets + repo manifest"] -. "unlocked only when needed" .-> D
    D --> S["backups<br/>~/.local/state/dotfiles"]
```

| Area | What is managed |
| --- | --- |
| **Desktop** | Plasma panel, shortcuts, window rules, gestures, cursor, fonts, factory OLED calibration, power behavior, lock screen, screenshots, clipboard history, emoji |
| **Terminal** | Ghostty, on-demand Herdr agent workspaces, tmux recovery, Zsh, full Bash, visibly minimal `mbash`, Powerlevel10k |
| **Development** | Git, Delta, fzf, Neovim, VS Code, Docker Engine, Lazygit, Lazydocker, language tooling |
| **Connectivity** | Tailscale and fullscreen company RDP files on native Kubuntu; Windows-host networking for WSL |
| **Applications** | Stable-provider installs for Bitwarden, Obsidian, ChatGPT Desktop with Codex, the Codex CLI, Vite+, and the declared package catalog |
| **Identity** | Per-device Ed25519 authentication and commit signing through Bitwarden and GitHub |
| **Safety** | Drift detection, selective KDE capture, automatic backups, rollback, secret scanning, and idempotence tests |

## Quick start

Starting with a blank drive? Follow [Kubuntu from scratch](docs/kubuntu-from-scratch.md)
for installer media, disk selection, first login and recovery.

### Bootstrap USB

Build a cross-platform first-login USB only from a clean commit that has been
pushed to its upstream:

```bash
dotfiles bootstrap-media create --device /dev/disk/by-id/usb-VENDOR_MODEL_SERIAL-0:0
```

The command re-identifies the removable USB, rejects system disks and mounted
targets, and requires the current serial plus `ERASE` before formatting one
portable FAT32 partition. The drive contains a checksummed Git bundle and
Kubuntu, WSL, and Windows launchers. It deliberately contains no credentials,
vault export, private repository history, or uncommitted files.

Use `dotfiles bootstrap-media refresh --device ...` to update an existing `DOTBOOT`
drive, or `dotfiles bootstrap-media verify --path /run/media/$USER/DOTBOOT` to verify
one without changing it. On a new machine, follow `START-HERE.txt`; the guided
flow installs Chrome and Bitwarden before requesting GitHub and Bitwarden CLI
authentication.

The USB seeds and verifies the repository, then `START-LINUX.sh` automatically
fast-forwards from the public GitHub `master` when online. A bootstrap fix no
longer requires moving the USB back to its builder; rerunning the same launcher
on the target computer picks up pushed fixes and falls back to the verified USB
bundle when offline.

### Kubuntu or WSL

```bash
git clone https://github.com/DovieW/dotfiles ~/repos/dotfiles
~/repos/dotfiles/bin/dotfiles bootstrap --profile kubuntu-laptop
```

For desktops use `kubuntu-desktop`. For WSL use `wsl-personal` or `wsl-work`.
Bootstrap checks prerequisites, establishes the device identity, prepares
credentials, and applies the selected profile. It links the canonical CLI to
`~/.local/bin/dotfiles`, so every later command is simply:

```bash
dotfiles
```

Both Kubuntu profiles install a [ScanNCut USB rule](config/udev/70-dotfiles-scanncut.rules)
for the Brother SDX125 (USB ID `04f9:210f`). To apply just this rule, use
`dotfiles apply --profile kubuntu-laptop --tags scanncut` or substitute
`kubuntu-desktop`. The active local desktop user gets access on connection.
Chrome still asks you to select the cutter. If the cutter has powered off,
turn it on and verify that `lsusb -d 04f9:210f` lists it before troubleshooting
the browser. The rule does not enable other Brother devices.

For managed browser work in WSL, use [`dotfiles wsl-browser`](docs/wsl-browser.md).
It finds saved environments by repository, folder, or description and opens
a visible WSLg Chrome window by default. Use `--invisible` only on request.

Unknown computers receive a safe baseline rather than every machine-sensitive
setting. Bootstrap writes a local agent handoff; open a coding agent in the
repository and say **“Finalize this computer.”** The durable protocol is in
`AGENTS.md`, with operator details in `docs/finalize-computer.md`. A tracked
`devices/<device-id>.yml` lets later installs recognize and restore a finalized
computer automatically.

Every resumed bootstrap runs `dotfiles preflight --profile ...` checks for hostname
and logical-device drift, free space, interrupted package state, and executable
application storage. A failed phase writes the sanitized report
`~/.local/state/dotfiles/bootstrap-support.txt` so diagnostics can be shared
without copying raw credentials, network identity, or Ansible logs.

### Windows

Use the matching PowerShell entry point:

```powershell
git clone https://github.com/DovieW/dotfiles "$HOME\repos\dotfiles"
& "$HOME\repos\dotfiles\bin\dotfiles.ps1" bootstrap --profile windows-host
```

Windows is deliberately inventory-first. Bootstrap checks Git, Bitwarden CLI,
GitHub CLI, and PowerShell, then prints exact remediation commands instead of
silently installing applications.

For interactive Git Bash, source `$HOME/repos/dotfiles/config/shell/git-bash.sh`
from `~/.bashrc` using the absolute checkout path. This opt-in setup keeps
the Git for Windows prompt, keybindings and completion. It adds basic aliases,
`cdcyg`, `cclip` and the shared coding commands.
Keep machine-specific network settings in local startup files.

### Termux

```bash
git clone https://github.com/DovieW/dotfiles ~/repos/dotfiles
~/repos/dotfiles/bootstrap-termux.sh
```

## Everyday use

The no-argument palette is the primary interface:

```bash
dotfiles
```

The most useful direct commands are:

```bash
dotfiles update                         # upgrade everything managed on this machine
dotfiles doctor --profile kubuntu-laptop
dotfiles save                           # fzf review → test → signed commit → push
dotfiles apply --profile kubuntu-laptop
dotfiles panel                          # choose a native Plasma taskbar profile
dotfiles clipboard                     # verify clipq, secondary CopyQ and Emoji Picker
dotfiles repos sync --profile kubuntu-laptop
```

### Mac Rex connections

The [mac-rex profile](docs/mac-rex.md) installs Rex and saves Desktop and IdeaPad as SSH hosts.
Open Rex and start or resume chats manually.

### Rex

Both Kubuntu profiles and personal WSL install the Rex CLI and local server binary in
`~/.local/bin`. Run `dotfiles apply --profile kubuntu-desktop --tags rex` or substitute
`kubuntu-laptop` to provision just Rex. Check with `rex version` and `rex ls --json`.
Setup checks the stable channel and verifies the archive checksum. Upgrades
back up the previous binary and leave newer versions and running sessions alone. Remote host registrations stay local.

### Printing and scanning

Both Kubuntu profiles include CUPS, Avahi, KDE Print Manager, IPP over USB,
SANE AirScan and Skanpage. Queues and default printers stay local.

Once the Epson ET-8550 is on the same network, check `lpstat -e` for printing
and `airscan-discover` for scanning. Use **System Settings → Printers** to add
a persistent driverless IPP queue if needed. For documents, set
`lpoptions -p QUEUE -o fit-to-page=true` with the actual Epson queue name
and check the print preview. Open **Skanpage** to verify scanner selection.

### Virtual machines

Kubuntu profiles install KVM/QEMU, libvirt, and **Virtual Machine Manager**.
Use the GUI to create and operate VMs; see [Windows VM setup](docs/virtual-machines.md)
for installation, resource defaults, firmware, TPM, and guest drivers.
Apply just the host setup with `dotfiles apply --profile kubuntu-laptop --tags virtualization`.

### CodexBar

Both Kubuntu profiles install the official CodexBar desktop app and matching CLI
from checksum-verified Linux releases. Open **CodexBar** from the Plasma launcher
to see usage for your existing Codex login. The app starts in the background at
login by default and preserves the login startup choice from Settings.

Apply only CodexBar with `dotfiles apply --profile kubuntu-laptop --tags codexbar`
or use `kubuntu-desktop` on a desktop. `dotfiles update --apps` includes both components.
If an update reports a running copy with replaced code, quit CodexBar from its
tray menu and reopen it to load the update.

### Image generation

The Linux shell profile provides `imagegen`, a concurrent image-generation TUI
and agent CLI. On first use the bootstrap launcher installs the latest
checksum-verified binary from the private `DovieW/imagegen-cli` GitHub repository.
GitHub CLI is included in the profile; sign in with `gh auth login` using an
account with repository access. No API credentials are stored in dotfiles.

```bash
dotfiles imagegen install
dotfiles imagegen update
dotfiles imagegen check
imagegen
imagegen schema --json
```

`dotfiles update` updates imagegen with the other shell applications; `dotfiles doctor`
checks its release checksum and executable version. Set `IMAGEGEN_VERSION=0.2.1`
to pin a release. Linux x86-64 and WSL use the standalone executable without
Node.js or Bun. Managed releases live under
`~/.local/share/dotfiles/imagegen/releases`; the current binary is linked into
`~/.local/bin/imagegen`. Activation is atomic. Updates report stale running
sessions and leave generation jobs running until you finish/pause and reopen.
The image library stays in `~/imagegen` and credentials remain in the app's
system-wallet entries or environment.

### Transcription

The Linux shell profile installs
[`transcribe`](https://github.com/DovieW/transcribe-cli), the standalone public
TypeScript/OpenTUI application for Linux and WSL. Dotfiles downloads the latest published,
checksum-verified GitHub release on install and update (`dotfiles transcribe update`
or `dotfiles update`). Set `TRANSCRIBE_VERSION` to explicitly pin a release; running it needs neither Node nor Bun. Use the
action launcher without arguments or its clean scriptable interface:

```bash
transcribe
transcribe run recording.mp4 --name interview --provider openai --model gpt-4o-transcribe
transcribe run 'https://www.youtube.com/watch?v=…' --provider youtube-transcript
transcribe resume RUN_ID
transcribe restart RUN_ID
transcribe compare RUN_A RUN_B
transcribe export RUN_ID --format json --output ./transcript.json
transcribe doctor
```

The library supports local media, individual YouTube videos, playlists,
existing YouTube subtitles and cleanup, Groq/OpenAI/Fireworks, bounded retries,
chunk concurrency, safe pause/resume, named alternative runs, TXT/JSON export,
and a searchable transcript workbench. The top-level Quick Transcribe action
uses the remembered settings, starts immediately after local-file selection,
and opens the completed transcript. Viewer search, match navigation, terminal
clipboard copy, timestamp/speaker formatting, and `$EDITOR` handoff are built
in. Normalized audio and work files remain in the central XDG library rather
than cluttering source directories.

SQLite indexes the library under `~/.local/state/transcribe`; portable
`source.json` and `run.json` manifests remain beside artifacts. Settings are
stored with mode `0600` under `~/.config/transcribe`. Existing dotfiles users
continue using their earlier library automatically, and managed Bash-era runs
are imported idempotently on first launch. Run `transcribe migrate PATH` for an
explicitly selected older work directory.

The model picker follows the selected provider. OpenAI offers `whisper-1`,
`gpt-4o-mini-transcribe`, and `gpt-4o-transcribe` for ordinary transcription;
enabling diarization selects `gpt-4o-transcribe-diarize`. Groq offers
`whisper-large-v3` and `whisper-large-v3-turbo`. Fireworks retains its
`whisper-v3` and `whisper-v3-turbo` choices.

The comparison UI first chooses one source and exactly two completed named runs;
it can also accept external TXT files. OpenAI `gpt-5.6-luna` returns an
ephemeral judgment that is never added to the library.

Credentials come only from `GROQ_API_KEY`, `OPENAI_API_KEY`, or
`FIREWORKS_API_KEY` in the current process environment. The program never
prompts for, stores, or retrieves keys from Bitwarden.

### Keyboard shortcut reference

`Meta+Shift+/` (Windows+Shift+/, the `?` key on a US keyboard) opens a
searchable shortcut reference. It reads this computer's assigned KDE shortcuts
and Remmina host-key shortcuts each time it opens. It opens on **Custom**, with
**All** and **Defaults** tabs and application filters that wrap to fit the window. CopyQ includes
clipboard history and pasting a clipboard image as a temporary path; screenshots
have their own tab. Search filters the selected tabs by action, key, or application.
Press Escape to close. The popup is installed with clipboard setup.

Custom includes dotfiles actions, KDE bindings changed from their recorded defaults,
and configured Remmina host-key shortcuts. Defaults shows active KDE bindings that
match their recorded defaults. Unassigned KDE actions are omitted.

The **Codex CLI** tab reads user overrides from `$CODEX_CONFIG_FILE` or
`${CODEX_HOME:-~/.codex}/config.toml`, including explicit unbindings. It also includes
a reference of common classic-mode defaults verified against
[CLI 0.169.0](https://github.com/openai/codex/blob/rust-v0.169.0/codex-rs/tui/src/keymap.rs).
Project/session overrides, terminal key handling, context conflicts, and other CLI
versions can affect the effective bindings; use `/keymap` inside Codex for the full
current list. The popup never launches Codex or changes its configuration.

### Clipboard and emoji that behave naturally

On KDE, **Meta+V** and **Ctrl+Grave** open clipq. Choose a clip with
Enter, then paste with Ctrl+V. The user service starts recording at login
without opening the picker. Use `clipq status` to check it and `clipq review`
to review possible secrets. clipq stores unencrypted history indefinitely.

CopyQ records independently in the background. Its own app launcher opens
the secondary history. Deleting clips and filtering secrets in clipq have
no effect on CopyQ. See [maintenance](docs/maintenance.md) for presentation
and backup behavior.

Choose the Print Screen target in **Instant Menu → Displays**. Alt+Print
and Meta+Print copy the active window. Meta+Shift+S copies a selected region.
Meta+Ctrl+Shift+S opens the editor. The KWin shortcut names stay stable
across upgrades. Each copy shortcut launches an independent capture with
`systemd-run --user`. The old image remains pasteable if you press Escape
or a capture fails. A successful copy replaces it and releases the previous
clipboard owner. The launchers allow quick repeats without hitting the
usual five starts in ten seconds.

In **Desktop Mods → Screenshot Tools → Screenshot feedback**, opt in to the
fast KWin helper and choose optional completion cues. None, sound off and
notifications off are the defaults. Grant only the installed native capture
executable. Turning fast capture off restores the portal, Spectacle and
Flameshot paths. Keep screen capture and clipboard behavior in Desktop Mods.

`Meta+.` opens [jockel09/emoji-picker](https://github.com/jockel09/emoji-picker),
a small on-demand Plasma/Wayland picker. It searches emoji, favorites, recents,
and kaomoji, inserts the selection into the focused application through
`ydotool`, then closes. It has no background daemon. Dotfiles installs the
latest stable tagged source without compiling or running the upstream installer;
recent history stays local while portable preferences and favorites live in
`config/emoji-picker/config.json`.

Every action is available under the **Clipboard and Emoji** fzf menu or directly:

```bash
dotfiles clipboard history
dotfiles clipboard emoji
dotfiles clipboard status
dotfiles clipboard update
```

### Four taskbars, one source of truth

`dotfiles panel` switches among four built-in Plasma layouts without installing a
dock, theme bundle, or third-party widget:

- **Windows Classic** — the default full-width 40px taskbar with stable icon positions
- **Windows Refined** — a floating 94% taskbar with stable icon positions
- **Centered Compact** — a floating 62% left-aligned icon taskbar
- **Unified Pill** — a fit-content task, tray, and clock pill with a compact
  Windows-style Start icon; Meta and Alt+F1 open Kickoff

Notification toasts use an explicit bottom-right anchor in every profile, so
their position does not follow a centered System Tray.
All four profiles preserve one manually sortable pinned-app order, while
running windows appear only on their own virtual desktop. Ghostty is the narrow
exception: its KWin rule makes it available on every desktop. An expanding
spacer keeps the tray and 12-hour clock at the right edge.

The selected profile is host-local and survives a normal `dotfiles apply`. Use
`dotfiles panel list`, `dotfiles panel status`, or `dotfiles panel use NAME` for scripting.
Panel replacement, rollback, `panel status` and `doctor` check that Klipper
exposes its clipboard read and write methods without accessing the clipboard.
If the layout was applied but Klipper is missing, save any clipboard data,
run `systemctl --user restart plasma-plasmashell.service` and verify with
`dotfiles panel status`. This keeps the selected layout and avoids a second panel rebuild.

After dragging pinned apps or changing System Tray entries, `dotfiles panel save`
captures the pinned order plus the tray's **Always shown**, **Shown when
relevant**, and **Always hidden** policy, validates it, and commits and pushes
the manifest.
Every switch records a recovery snapshot and prints its rollback ID. Normally,
switch back visually with `dotfiles panel use windows-classic`; the snapshot remains
available for deeper recovery.

### Update without babysitting providers

`dotfiles update` coordinates the native stable channels for:

- APT and curated external Debian packages
- Homebrew and exception-only Snap packages
- Tmux plugins
- Codex and Vite+
- Neovim plugins and curated Mason tools

Use `dotfiles update --check` for a read-only report, or `--system` / `--apps` to
limit the scope. The Kubuntu profile is inferred on this laptop; explicit
profiles remain available for multi-profile machines such as WSL.

Checks run concurrently, and each provider prints as soon as it finishes, so a
slow Neovim or network-backed application check does not hide faster package
manager results. Every pending item includes its exact installed and available
version (or plugin commit), plus the provider's elapsed time:

```text
Checking 6 providers in parallel; results appear as they finish.
[UPDATES] APT: 2 available (0.8s)
  git   1:2.45.2-1ubuntu1 -> 1:2.45.2-1ubuntu1.1
  curl  8.5.0-2ubuntu10.6 -> 8.5.0-2ubuntu10.8
[OK] Homebrew: up to date (1.2s)
```

### Capture a setting you just changed

`dotfiles save` turns desktop customization into a short, reviewable workflow. It
finds changed managed files, previews them with Delta, supports multi-select,
runs validation, creates a signed commit, and pushes it.

```bash
dotfiles save
dotfiles save spectacle   # limit the picker to Spectacle and its shortcuts
```

KDE changes are protected by three-way drift detection. Dotfiles will stop
instead of overwriting a setting changed both locally and in the repository.

### Diagnose before guessing

```bash
dotfiles doctor --profile kubuntu-laptop
```

Doctor checks the package providers, shell, Git identity and signing, SSH-agent
routing, Docker, Tailscale, Remote Desktop files, KDE state, factory display
policy, power policy, NVIDIA driver, touchpad, terminals, editors, fonts, lock
screen, and Codex Remote Control. Failures include the command needed to repair
them.

## Opinionated by design

- **Latest stable wins.** Workstation programs follow their supported stable
  channels instead of accumulating arbitrary version pins.
- **Packages have owners.** APT handles system integration; Homebrew handles
  shared modern CLI tools; official repositories and release channels handle
  the applications they publish.
- **Snap is exception-only.** No application is currently managed through it,
  and Flatpak is not introduced.
- **Configuration is public; identity is not.** Private keys, tokens, work
  values, proprietary fonts, and private repository lists never enter Git.
- **Apps may own runtime state, not canonical preferences.** Portable settings
  live here; caches, histories, wallets, screen topology, and session residue
  remain local.
- **Changes are recoverable.** Replaced files are backed up under
  `~/.local/state/dotfiles/backups` before mutation.

## Credentials without secret sprawl

Dotfiles stores the non-secret official repository manifest; Bitwarden stores
optional private entries and one deterministically named Ed25519 key per
physical device and account. Kubuntu and Windows use
Bitwarden’s SSH agent; WSL and Termux receive permission-locked key files during
explicit setup.

Bitwarden session tokens stay in-process and are never exported or persisted.
`dotfiles` leaves the CLI login intact by default; set
`DOTFILES_BW_LOCK_AFTER_USE=1` to explicitly lock a vault session opened by
`dotfiles` after the command finishes. A caller-supplied `BW_SESSION` remains under
the caller's control.

Each new process may still request the master password because `BW_SESSION` is
not persisted. If cached CLI crypto state is stale, `dotfiles` offers one explicit
logout/login recovery.

Private keys, tokens, environment files, Bitwarden data, and proprietary
Microsoft font files are never committed.

The bootstrap USB follows the same boundary. Recovery codes and emergency vault
material belong on a separate recovery artifact, not on convenient setup media.

The official baseline repository set lives in `repositories/official.yml` and
is cloned after GitHub authentication. All supported computer profiles receive
the General and BnH vaults plus homelab, nvim-config, openclaw-infra, and
vscode-workspaces. The Personal vault is also cloned everywhere except
`wsl-work`. Optional private manifest entries can still live in Bitwarden.

To create the private bootstrap note on a new vault:

```bash
dotfiles secrets initialize \
  --draft ~/.config/dotfiles/bootstrap-draft.json
```

The command refuses to overwrite an existing `dotfiles/bootstrap-v1` item.

## A few favorite details

- Ghostty opens a clean shell; `herdr` or `t` enters the persistent agent workspace.
- `mbash` provides an unmistakably minimal Bash with no network or plugin work;
  `fullbash` switches back to the complete environment.
- `clip` and `cclip` provide Windows-style clipboard commands everywhere.
- FZF shares one visual language across the shell, Git, PowerShell, Neovim,
  and `dotfiles`, while each picker keeps a context-specific preview.
- The Plasma desktop behaves like a carefully edited version of Windows:
  familiar Meta shortcuts, immediate auto-hide panel, task view, window rules,
  custom gestures, Windows fonts, and a minimal leaves lock screen.
- Codex Remote Control is supervised by a persistent user service, survives
  logout and reboot, and tracks the core bundled with Desktop to prevent shared
  state version mismatches.

## Repository map

```text
bin/          dotfiles CLI and PowerShell adapter
profiles/     profile inheritance, features, and package selections
packages/     canonical package and release-channel manifests
ansible/      Kubuntu and WSL convergence
config/       portable application and desktop configuration
scripts/      focused installers, provisioning, and safety helpers
schemas/      versioned configuration contracts
tests/        Linux, shell, profile, PowerShell, and safety validation
docs/         architecture, maintenance, migration, and troubleshooting
```

## Documentation

- [Architecture](docs/architecture.md) — boundaries, providers, profiles, and
  design decisions
- [NixOS assessment](docs/nixos-assessment.md) — workstation fit, migration costs, and a proposed trial
- [Maintenance](docs/maintenance.md) — adding packages, saving configuration,
  updating, and rollback
- [Docker](docs/docker.md) — native Docker Engine on Kubuntu and WSL
- [Tailscale](docs/tailscale.md) — installation and enrollment boundaries
- [NoMachine](docs/nomachine.md) — Tailscale-only Plasma Wayland remote desktop
- [Guest View](docs/browser-kiosk.md) — restricted browser profiles, starting with Google Photos,
  installation, enrollment, and required acceptance checks
- [Homelab](docs/homelab.md) — private TrueNAS inventory, tailnet policy, and guarded operations
- [Migration ledger](docs/migration-ledger.md) — where the old configuration
  went
- [Troubleshooting](docs/troubleshooting.md) — actionable recovery paths

## Validation

The complete local suite validates schemas, Python, Bash, Ansible, Neovim,
public-repository safety, and platform adapters:

```bash
./tests/run
```

Kubuntu receives real runtime and repeat-apply validation. WSL, Windows, and
Termux remain implementation-complete with static and check-mode validation
until exercised on their respective machines.

---

<div align="center">

Built to make the next clean install boring—in the best possible way.

</div>
