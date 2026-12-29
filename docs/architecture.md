# Architecture

## Repository boundary

This repository contains portable configuration, setup logic, schemas, and
documentation. The private `files` repository continues to contain projects,
exports, backups, third-party bundles, and private service state.

Secrets and optional private repository entries live in Bitwarden. The
non-secret baseline clone set lives in `repositories/official.yml`; an exact
private duplicate is ignored and a conflicting name, URL, or destination is
rejected. Generated identity files live under `~/.config/dotfiles` with mode
`0600`. Runtime state and rollback data live under
`~/.local/state/dotfiles`.

## Profiles

Profiles are JSON-formatted YAML documents so the bootstrap can parse them with
Python's standard library before Ansible is available. A profile inherits zero
or more parents, enables features, selects a personal or work identity, and
adds provider-specific packages.

Linux package ownership is intentional:

- APT owns system libraries, desktop integration, KDE, and the login shell.
- Homebrew owns modern cross-distribution CLI tools.
- Official GitHub stable releases own Bitwarden Desktop and Obsidian; their
  release-provided SHA-256 digests are verified dynamically.
- The official stable channel owns the standalone Codex CLI release.
- The official stable channel owns Vite+ on Kubuntu and WSL.
- Docker's official stable Ubuntu APT repository owns native Docker Engine,
  Compose, and Buildx on Kubuntu and WSL.
- Tailscale's official stable Ubuntu APT repository owns the native Kubuntu
  client. The Windows client is inventory-only, and WSL uses the Windows host
  rather than running a nested Tailscale node.
- NoMachine's verified official Debian package owns remote access to the
  physical Plasma Wayland session. Its NX daemon binds only to Tailscale.
- Snap is exception-only and no application is currently managed through it.
- Termux uses `pkg`.
- Windows manifests are records and never trigger application installation.

Program manifests declare ownership, source, and release channel rather than
freezing workstation versions. Apply upgrades managed APT, Homebrew, external
Debian, Snap, and Termux packages to the latest stable releases their providers
offer. Native supported updaters such as `vp upgrade` are valid and do not
create dotfiles drift. Project dependency lockfiles and project runtime pins
remain authoritative inside each project.

## Terminal

Ghostty is the preferred native Kubuntu terminal and is installed from
Ubuntu's current stable repository candidate. Its managed configuration removes
window decorations, the tab bar, and the scrollbar, starts maximized, and opens
the login shell directly. It uses the latest stable FiraCode Nerd Font Mono
release with contextual programming ligatures explicitly disabled and a solid
non-blinking bar cursor. Herdr is available on demand for persistent workspaces,
tabs, panes, agent status, and Ctrl-click URL handling. Tmux remains installed
as a recovery multiplexer. Konsole and Alacritty remain available as recovery
and comparison frontends.

## Docker

The `docker_engine` feature configures Docker CE from Docker's official Ubuntu
APT repository. Kubuntu and WSL use the same engine packages and command-line
plugins. WSL runs its own daemon inside the distribution; the profiles do not
install Homebrew Docker clients and do not use Docker Desktop integration.

The WSL preflight runs before Docker package mutations. It requires systemd and
rejects a CLI or active socket injected by Docker Desktop, preventing two
engines from competing for the same CLI and context. Docker and containerd are
enabled through systemd.
The interactive user is appended to the `docker` group, so the first apply
requires a WSL restart or a normal Linux logout/login before that membership is
active in every shell.

## Interactive memory pressure

Native Kubuntu profiles protect desktop responsiveness with compressed zram
swap and `systemd-oomd`. The zram device is capped at half of physical RAM or
8 GiB, whichever is smaller, uses zstd, and has higher priority than ordinary
disk swap. Its configured capacity is not reserved up front; physical memory
is consumed only for pages actually compressed into the device.

`systemd-oomd` monitors `user.slice`. It may terminate a high-pressure desktop
application when sustained memory pressure exceeds 50% for 20 seconds or total
swap use exceeds 80%. This deliberately sacrifices a runaway browser,
Electron application, or other user workload before reclaim I/O makes Plasma,
audio, input, and remote access unusable. Existing disk swap remains a
lower-priority fallback.

The Kubuntu profile also raises `fs.inotify.max_user_watches` to 524,288 so
editors, development servers, and other file-watching desktop applications can
monitor large workspaces. The setting is installed in `/etc/sysctl.d` and takes
effect during setup without requiring a reboot.

## Tailscale

The `tailscale` feature is enabled only for the native Kubuntu profile. Its
Ansible role validates Tailscale's signing-key fingerprint, follows the stable
repository for the active Ubuntu release, installs the latest package, and
enables `tailscaled`.

Remote infrastructure state is intentionally not stored in this public
repository. [`homelab.md`](homelab.md) documents the split: dotfiles owns local
clients and a forwarding shortcut, while private `DovieW/homelab` owns the
reviewed TrueNAS inventory and authoritative tailnet policy. Normal profile
apply never invokes a homelab mutation.

Authentication is machine state, not portable configuration. Apply never
stores an auth key and never joins a tailnet silently; the user performs the
one-time browser enrollment with `sudo tailscale up`. Subsequent applies
preserve the daemon state and existing node identity.

The Windows profile records `Tailscale.Tailscale` for native installation.
Neither WSL profile installs Tailscale. This follows Tailscale's guidance to use
the Windows host client instead of nesting Tailscale traffic inside Tailscale
traffic, which can break connectivity.

## KRdp and NoMachine

The `kubuntu-desktop` profile uses Plasma's native KRdp server as its preferred
interactive remote desktop. The managed user service binds TCP 3389 only to the
active Tailscale IPv4 address, authenticates the current case-sensitive Linux
username through PAM, and streams the existing primary Plasma output through
the desktop portal. Its TLS private key is mode `0600` local state; neither it
nor an account password is committed. The laptop uses Homebrew's H.264-capable
XFreeRDP client in fullscreen smart-sizing mode. A KDE password dialog feeds
the password over an anonymous pipe, never a process argument or file.
The client explicitly selects TLS RDP security for KRdp's PAM login;
NLA/NTLM negotiation expects a SAM credential rather than the Linux password.
Client failures show an error dialog after restoring the display and audio,
with connection details available in the laptop's user journal.

NoMachine and KRdp share one reference-counted panel manager. It discovers
current Plasma panel IDs on every connection, keeps all panels visible while
either transport is active, and restores the original hiding modes only after
the final remote session ends.

KRdp exposes an existing logged-in Plasma session rather than the SDDM login
screen. Ordinary key-only SSH therefore remains the recovery path after a
reboot when nobody has logged into Plasma. Physical autologin is deliberately
not enabled.

The native Kubuntu profile can use NoMachine's free edition to mirror the existing
Plasma Wayland session with client-aware display resizing. The NX listener is
bound to the current Tailscale IPv4 address; LAN discovery, NoMachine Network,
and UPnP mapping are disabled. This keeps remote desktop private without making
the NoMachine relay service or a public router port part of the design.

NoMachine remains installed only while KRdp receives live acceptance on the
desktop. It is not the preferred launcher and can be retired after KRdp video,
input, clipboard, scaling, and reconnect behavior are verified.

MeshCentral remains a separate management channel. It continues to provide
inventory, terminal, and file access even though its desktop viewer does not
support the workstation's Wayland session.

## Visual Studio Code

Native Kubuntu installs the current VS Code stable package from Microsoft's
official APT repository. The role validates Microsoft's signing-key
fingerprint, pins `code` to `packages.microsoft.com`, and follows the repository
rather than freezing an editor version. WSL continues to use the Windows-host
editor and its supported Remote WSL integration.

## Remote Desktop files

Both Kubuntu profiles build Reminenow from a pinned private Git revision on
first setup, using the Homebrew FreeRDP runtime. The installer checks the package,
libraries and WebAuthn channel before enabling it. Reapplying keeps an existing
local build and reports any sessions that need reopening.

The managed desktop entry owns both `application/x-rdp` and
`application/x-remmina`. The dispatcher passes files to Reminenow. Only
token-bearing F5 downloads use the Work helper and its temporary mode-0600
profile. Personal connections stay on the current desktop. Stock Remmina is
an optional manual backup.

After a successful Work launch the helper schedules deletion of the unchanged
download after 30 minutes. Moving the file out of Downloads preserves it.
A failed launch leaves the file in place.

## Adapters

`bin/dotfiles` is the canonical command on Linux, WSL, and Termux. It resolves
profile inheritance before calling Ansible. It also has a direct mode used by
Ansible to install portable links idempotently.

`bin/dotfiles.ps1` provides Windows prerequisite checks and configuration. It never
installs applications or prerequisites.

## JavaScript toolchain

Vite+ is the primary JavaScript toolchain entry point on common Linux profiles.
Its stable-channel ownership lives in `packages/vite-plus.yml`. Bootstrap
installs the latest stable release with Node-manager shell mutation disabled,
then generates the supported environment file under `VP_HOME`.

The shared shell configuration exports `VP_HOME` and places `VP_HOME/bin` on
`PATH`. Bash and Zsh source the generated environment after their completion
systems are available, enabling the `vp env use` current-shell wrapper and
dynamic completions. Generated runtimes, package managers, shims, caches, and
the environment file remain machine-local under `~/.vite-plus`.

## Neovim

Kubuntu and both WSL profiles use the same Neovim configuration from
`config/nvim`, linked at `~/.config/nvim`. Homebrew owns the latest stable
Neovim, Stylua, and Tree-sitter CLI releases so the editor version does not
depend on an older distribution package.

The configuration is deliberately modular and smaller than the retired
Kickstart fork. lazy.nvim loads a reviewed plugin set and `lazy-lock.json`
records a tested plugin graph. The lockfile is a compatibility artifact, not a
policy of permanently freezing versions: personal profiles test candidate
updates in isolated XDG directories and advance it automatically after the
candidate passes.

fzf-lua is the single fuzzy-picker interface. Oil owns directory editing,
Harpoon owns the short working-file list, and native undo plus the state
directory preserve editing history. Gitsigns, Diffview, and the existing
Lazygit CLI provide progressively deeper Git views. The UI remains conventional
and stable: GitHub Dark, Lualine, and Which-key, without message, dashboard, or
animation replacement layers.

Language support is curated for Lua, shell, Python, JavaScript/TypeScript,
HTML/CSS, JSON/YAML/TOML, Markdown, Docker/Compose, and SQL. Mason installs
their editor-local servers and tools; Neovim's current native LSP API owns
clients, Blink owns completion, Conform owns explicit formatting, and nvim-lint
owns diagnostics. Formatting is manual. Autosave is guarded against special,
unnamed, read-only, and non-file buffers.

Minuet is available as a manual-only Blink completion source for API-backed AI
completion. It makes no automatic requests and never stores a provider key:
when deliberately enabled, it reads `OPENAI_API_KEY` only from the launching
environment. The VS Code Neovim extension uses the same executable but detects
`vim.g.vscode` and loads a deliberately lean editing-only configuration, leaving
the VS Code UI, language tooling, completion, and file explorer under VS Code.

The old `DovieW/nvim-config` repository remains unchanged as historical
reference. It is not deployed and is not a second source of truth.

## Fuzzy-picker interface

`config/fzf/fzfrc` is the shared presentation layer for every external FZF
surface. It deliberately contains only colors, borders, padding, indicators,
and selection styling. Shell widgets, `fzf-tab`, `dotfiles`, Git helpers, and
PowerShell each choose geometry appropriate to their workflow.

Preview ownership follows the same boundary. The portable
`dot-fzf-preview` helper renders files with `bat` and directories with `eza`,
with standard-command fallbacks. Git and `dotfiles` provide semantic previews of
their own, while history and SSH selection remain compact. Neovim's fzf-lua
uses the same visual language but retains native editor previews and
highlighting.

The managed `transcribe` program is a compiled Bun/TypeScript application using
OpenTUI and SolidJS. The common shell feature links a bootstrap entry point;
`dotfiles transcribe install` and `dotfiles transcribe update` resolve the latest published
GitHub release, verify its accompanying SHA-256 checksum, and atomically make
it current. `TRANSCRIBE_VERSION` provides an explicit version override. Check
mode compares against the latest release without changing files or restarting
programs. Existing transcription jobs keep running; reopen older processes
after safely pausing their jobs to activate the new binary. Bun, Node, and `node_modules` are build-time concerns only.

One domain layer serves both the action-oriented TUI and the clean CLI. A
SQLite library owns source, named-run, chunk, playlist, and lifecycle state in
WAL mode. Versioned per-source and per-run JSON manifests make artifacts
inspectable and allow recovery. Source audio is normalized into a shared cache;
run directories contain only settings, checkpoints, logs, and TXT/JSON output.
Jobs are attached, stop scheduling work when paused, finish active requests,
and resume from transactional chunk checkpoints.

Provider adapters expose explicit model capabilities so language fields,
prompts, timestamps, upload limits, and diarization cannot form unsupported
combinations. Credentials are read exclusively from the current environment.
No key, comparison request, or comparison response is persisted.

## Device identity and secrets

The first bootstrap writes a stable logical device ID to
`~/.config/dotfiles/device.json`. WSL derives its default from the Windows host
so Windows and WSL share one physical-device identity.

New native computers receive a safe baseline before machine-sensitive
configuration. A privacy-bounded local inventory and finalization handoff let a
fresh coding-agent session complete the machine without relying on prior chat
history. Finalized recognition is durable in `devices/<device-id>.yml`; these
manifests contain reviewed policy but no raw hardware serials or secrets.

Bitwarden item names are deterministic:

```text
dotfiles/bootstrap-v1
dotfiles/ssh/<account>/<device-id>
```

The bootstrap item is a Secure Note whose notes contain JSON matching
`examples/bitwarden-bootstrap-v1.json`. SSH items use Bitwarden's SSH-key item
type. Kubuntu and Windows use Bitwarden's agent; WSL and Termux materialize the
same device key with mode `0600`. Git uses the public key file for SSH signing.

Bitwarden sessions are passed per command and are never written to startup
files. A session unlocked by `dotfiles` is locked in a `finally` path.

## KDE

Only the reviewed allowlist in `bin/dotfiles` is portable. KDE Wallet, recent files,
caches, session state, and KScreen's hardware identifiers are excluded. Every
replaced destination is backed up before a managed copy is installed, so KDE
and applications cannot mutate the repository during normal use.

The Kubuntu power policy never suspends automatically on AC, battery, or low
battery, and closing the lid does not suspend. Pressing the physical power
button still suspends, as do explicit Sleep actions in the UI. PowerDevil owns
the live desktop behavior; a matching systemd-logind drop-in is the fallback
if PowerDevil is unavailable.

Display topology remains host-local: connector positions, external monitors,
and KScreen UUIDs are never copied into Git. The Kubuntu laptop profile does,
however, own a hardware-matched internal-panel policy. It recognizes the
IdeaPad's Samsung `ATNA60HR01-0` OLED by EDID and provisions Lenovo's X-Rite
profiles from the mounted Windows installation. The proprietary profiles stay
machine-local under `~/.local/share/color/icc/lenovo`.

Two reversible SDR color modes are available through `dotfiles display`:

- `windows-native` is the managed default. It uses `LEN8BAD_Native`, matching
  Lenovo Vantage's saved Windows `ColorState` 7. This is the appropriate
  perceptual comparison with the user's previous Windows desktop.
- `factory-accurate` uses `LEN8BAD_Default`, Lenovo `ColorState` 4. It is the
  restrained factory-calibrated choice for color-managed work.

`dotfiles display status` reports the live mode. `dotfiles display use windows-native`
and `dotfiles display use factory-accurate` switch immediately without changing
resolution, scaling, refresh rate, or connector geometry. Running the full
Kubuntu profile restores `windows-native`. The mode is also reachable from
the FZF palette under **Save and configuration → Internal OLED color mode**.

The panel policy disables Adaptive Sync, uses automatic RGB range and link
color depth, and selects KWin's color-accuracy preference. Fixed 120 Hz avoids
uneven pointer motion observed when fullscreen Chromium and Electron windows
activated variable refresh. HDR and wide-gamut HDR
output remain disabled for the normal desktop because this Plasma version
cannot combine the managed ICC with HDR; SDR is the consistent daily-use
mode. KScreen's “automatic” color-resolution readout describes
negotiated transport/compositor precision and may show a 12-bit ceiling even
though the panel EDID describes a native 10-bit panel. Running
`dotfiles apply --profile kubuntu-laptop --tags display` reprovisions this policy
without replacing host-local geometry.

Windows Native mode also expands ordinary SDR/sRGB colors across the OLED's
native gamut. The managed KScreen policy therefore sets **sRGB color
intensity** to 100%. Chrome and Electron normally opt into Wayland's explicit
color-management protocol, which deliberately keeps their tagged SDR surfaces
inside accurate sRGB and bypasses that perceptual Windows-style expansion.
Managed Chrome, VS Code, Obsidian, and ChatGPT launchers disable
`WaylandWpColorManagerV1` so their UI follows the same native-gamut presentation
as Plasma. This is an intentional appearance preference, not a color-accurate
workflow; switch to `factory-accurate` when restrained sRGB rendering matters.

The default Chrome launcher also disables `WaylandWpColorManagerV1` on the
Kubuntu desktop to work around washed-out SDR colors. This does not enable the
laptop's OLED display policy or change the desktop monitor's color settings.

Both interactive launchers pass `--force-prefers-no-reduced-motion` so sites
can animate even when desktop animations are off. This applies from the next
full Chrome start. Sites may still provide their own motion controls.

On Kubuntu, use `google-chrome` or `/usr/bin/google-chrome` for automation.
The `chrome-launcher` Ansible tag registers a root-owned launcher with Debian
alternatives at priority 250, above Google's 200. Manual selections are
preserved. The package-owned stable executable remains the final launch target.
To undo this selection, run
`sudo update-alternatives --remove google-chrome /usr/local/libexec/dotfiles/config/chromium/google-chrome`
and skip the launcher task on future applies.

For HTTP(S) and local file URLs with optional `--new-window` or `--new-tab`,
the launcher checks the profile's live Chrome PID and loopback listener before
asking DevTools to create tabs. Chrome may ask for debugging permission.
It never enables debugging or attaches to existing tabs. If an advertised
endpoint fails, the request stops to avoid a duplicate launch or Chrome's
unresponsive-process kill timeout. Without a running Chrome or an advertised
endpoint, normal Chrome startup and forwarding still apply. KDE uses the
managed `google-chrome-stable` name for regular interactive launches.
Incognito, explicit profiles and other special flags retain native behavior.

Performance policy uses performance on AC, balanced on battery, and power-saver
at low battery. Display brightness remains under manual control, including at
20% charge or below and across charging, battery, and lid transitions.
PowerDevil's immediate profile-specific actions are disabled; the event-driven
`dot-lid-power` graphical-session service applies battery policy after five
stable seconds and requires 30 stable seconds before restoring AC performance.
This prevents a noisy charger or firmware signal from rapidly alternating
performance mode. If the signal never stabilizes for 30 seconds, it falls back
to the safer battery policy. Lid changes remain immediate: closing temporarily
forces power-saver, while opening restores the source policy.
This lowers heat and power draw while closed without changing the deliberate
no-sleep policy. The same
closed-to-open event asks PowerDevil to wake the internal display so it does
not remain in DPMS power-off until the next input event.

The finalized `dovie-ideapad-linux` device adds a system-level transport
safety policy without changing the shared laptop profile or the desktop. Lid
closure still does nothing immediately, but five continuous closed hours force
suspend regardless of AC power, workload, attached displays, or remote
sessions. Every suspend arms a wake-capable fifteen-hour hibernation deadline.
Any earlier resume while the lid remains closed hibernates immediately; an
actual hibernation failure powers the machine off. Opening the lid clears the
closed timer, and an open laptop still never sleeps automatically. The
hibernate image is stored in this machine's existing unencrypted swapfile, an
explicit device-level security tradeoff.

Kubuntu installs the NVIDIA
desktop driver currently marked recommended by `ubuntu-drivers`, without
hard-coding a driver branch, and keeps hybrid graphics in PRIME on-demand mode
so Intel drives the desktop while NVIDIA remains available for explicit workloads. On the
IdeaPad Pro 5 16IAH10, the optional `nvidia-powerd` Dynamic Boost daemon is
disabled because driver 595.84 crashes while querying the current PZCN55WW
firmware. This does not disable GPU acceleration or runtime D3 suspension; it
only removes Dynamic Boost's extra CPU/GPU power shifting under load. Reassess
the workaround after a future NVIDIA driver or Lenovo firmware update.

The Kubuntu desktop has four declarative, always-auto-hidden native Plasma
panel profiles. Windows Classic is the full-width 40px default, Windows
Refined floats at 94%, Centered Compact uses a 62% bar, and Unified Pill fits
a Windows-style launcher, tasks, tray, and clock into one floating panel. All
four use Plasma's icon task manager so pinned applications retain one stable,
manually draggable launch-in-place order while running windows remain filtered
to their virtual desktop. The declarative manifest is the source of truth while Plasma-generated
containment IDs and geometry remain host-local. The selection is stored outside
Git and is reapplied after normal configuration reconciliation. No profile uses
Latte Dock, downloaded widgets,
or a global theme bundle. Every profile uses the same tracked Windows 11 Start
icon and also enforces the desktop's solid-black
color containment; taskbar switching never selects or installs an image
wallpaper. Folder View is filtered defensively so Plasma updates cannot make
files on `~/Desktop` visible again. The panel contains no pager or Show Desktop
widget. Every profile left-aligns its task list, shares the same ordered launcher
manifest, and keeps the tray and locale-driven 12-hour clock on the right.
After a scripted panel rebuild, apply restarts only Plasma Shell before
validation; Plasma's Icon Tasks model otherwise may retain a launcher list in
configuration while displaying only currently running windows.
Dolphin is the default folder handler on both Kubuntu profiles. Meta+E opens Dolphin
or focuses its existing window, switching to that window's virtual desktop.
Bitwarden and file managers use normal taskbar, pager, and Alt+Tab visibility.
Bitwarden's tray icon uses normal automatic visibility.
Nemo remains available, alongside Thunar and GNOME Files (Nautilus).
Meta opens Kickoff. Alt+Space opens a centered KRunner
instance whose Applications provider is the only enabled runner. The panel's
screen-edge highlight is disabled and its pointer activation delay is zero.
Meta+D exposes just the laptop desktop when extended. The four-finger downward gesture retains KDE’s global action and its Remmina exception.
KWin removes the entire system frame from maximized windows while retaining
Windows-style minimize, maximize, and close controls on floating windows.
Chrome and Obsidian are surgically configured to use native system frames, so
their maximized windows do not retain application-drawn controls or acquire a
second permanent title bar. The managed Chrome launcher repairs this preference
before each browser session because Chrome can rewrite profile Preferences from
memory when it exits. Profiles, vault lists, histories, and account data remain
untracked. KWin's native Hide Cursor effect removes the
pointer after one second without pointer motion, including after Meta+D, and
while typing ordinary text. Pointer movement restores it immediately.
The lock screen uses the public, user-local
`io.github.doview.dotfiles.lockscreen` Plasma shell package. It presents a
leaves wallpaper, centered Segoe clock, password field, and compact status
controls. The password field is always visible, focuses on the active display,
and accepts the first typed character immediately. Meta+L never inserts shortcut
text; Escape clears input without hiding the field, while preserving KDE's
screen-off behavior. One in-memory controller shares input across displays,
starts PAM immediately, and sends each submitted secret once a real prompt is
ready. A failed attempt retains KDE's minimum three-second retry interval and
honors longer PAM delays; a retry entered during the delay is queued in memory.
The software-rendering fallback omits blur. It never instantiates Plasma's media
component or an avatar.
The package declares the installed `org.kde.plasma.desktop` shell as its
fallback, while KScreenLocker retains its compiled emergency unlock UI.

The dark-leaves wallpaper is provisioned from the private
`~/repos/files/leaves_wallpaper.jpg` asset into
`~/.local/share/wallpapers/dotfiles`; the public repository tracks the policy
and source path but never the image itself. Segoe UI Variable is likewise
referenced but not distributed, with the system sans-serif font as the runtime
fallback. A missing private source produces an actionable skipped result
rather than installing a broken image reference.
GitHub Dark is a tracked KDE color scheme layered onto Breeze components, so no
third-party Plasma code is required.

Plasma 6.6 does not expose configurable touchpad gestures. The Kubuntu profile
therefore enables the InputActions KWin plugin and tracks its YAML configuration
in `config/inputactions/config.yaml`. The mapping follows Windows: three-finger
horizontal swipes cycle applications, three-finger vertical swipes track finger
movement to adjust volume, and four-finger horizontal swipes use KWin’s Slide
effect to move virtual desktops with the fingers. Four-finger down exposes the desktop and four-finger up restores the
windows. A state-aware adapter works around KWin 6.6 ignoring direct
`showDesktop(bool)` DBus calls while avoiding the nondeterminism of blindly
toggling KDE's Show Desktop action.

The volume gesture sends four-percentage-point steps to a user socket. The
worker reads the output and its level at the start of the swipe, batches pending
steps, and updates Plasma's volume indicator directly over D-Bus. The worker
exits after a brief idle period. Plasma's volume-change sound is disabled in the
tracked `plasmaparc`.

InputActions follows the latest stable tags of its control-tool and KWin-plugin
repositories. Because the plugin links against KWin, the build state records
the installed KWin package version. A normal `dotfiles update` rebuilds it whenever
either a stable InputActions release or KWin changes. Only libinput-backed
three- and four-finger gestures are used, so the optional udev rule granting
raw touchpad-device access is deliberately not installed.

The laptop's CIRQ1080 I2C Precision Touchpad is subject to libinput issue
[#1297](https://gitlab.freedesktop.org/libinput/libinput/-/work_items/1297):
bursts of otherwise regular reports can be misclassified as impossible jumps,
causing libinput to discard real motion. A tightly matched local quirk disables
only libinput's jump detector on the Lenovo 83JM. This is a temporary workaround
and must be removed once the upstream arrival-time fix reaches Ubuntu. It does
not change pointer acceleration, scrolling, gesture recognition, or the
firmware's palm classification.

The laptop uses keyd to preserve the Copilot and Right Control key behavior.
Because keyd grabs the physical keyboard and re-emits it as `keyd virtual
keyboard`, libinput would otherwise see no activity from an internal keyboard
and disable-while-typing would not engage. The local libinput quirk database
therefore classifies that virtual keyboard as internal only on the Lenovo 83JM.
The normal libinput disable-while-typing timeout remains unchanged.

See [Remapping laptop hardware keys on Plasma](hardware-keys.md) for the
firmware-to-Plasma troubleshooting steps and the IdeaPad airplane key example.

Native Linux graphical applications receive
`SSH_AUTH_SOCK=${HOME}/.bitwarden-ssh-agent.sock` through systemd's
`environment.d` mechanism. This makes Obsidian and other desktop Git clients
use the same Bitwarden-held device key as interactive shells. The conflicting
Ubuntu `ssh-agent.socket` is masked because its startup hook would otherwise
replace the managed socket in systemd's user environment. Obsidian also exports
the Bitwarden socket in its wrapper and desktop-aware service so every launch
path is deterministic. Bitwarden starts at login and must remain running and
unlocked for SSH authentication or commit signing; the private key is never
materialized on Kubuntu.

`ksecretd` provides Secret Service on both Kubuntu profiles. Dotfiles selects
it for per-user D-Bus activation, masks the GNOME Keyring user units, and
removes GNOME Keyring's optional PAM module. This preserves Evolution's
package dependency and leaves previously encrypted keyring files in place.

`dot-desktop-wallet.service` checks the KDE-backed Secret Service collection after
graphical login and warns once if KDE Wallet stays locked. Its read-only probe
never reads secrets or requests an unlock. Dotfiles checks this dependency
before desktop credential setup and in `dotfiles doctor`, so a locked wallet is
reported directly instead of looking like a Bitwarden or GitHub failure.
Passwordless SDDM login cannot unlock an encrypted wallet; normal password
login remains the supported path.

### Imagegen release management

The shell profile links `imagegen` to its managed release, or to a first-use
bootstrap launcher when the release is absent. `dotfiles imagegen install/update/check`,
`dotfiles update`, and `dotfiles doctor` share `scripts/install-imagegen`. The helper uses
authenticated GitHub CLI access to the private repository, resolves the latest
stable release (or `IMAGEGEN_VERSION`), validates the named asset in `SHA256SUMS`,
checks the binary version in temporary app directories, and atomically activates
a versioned install. Executable inode audits report older or uninspectable owned
processes without restarting jobs. Existing image data, configuration, and
wallet entries are independent of executable deployment.
