# Maintenance

## Add a package

```bash
dot package add ripgrep --profile common-linux
dot package add libssl-dev --profile wsl-personal --provider apt
```

The command edits the manifest and applies the package role on Linux. It never
commits. On Windows, specify `winget`, `scoop`, or `psgallery`; the package is
recorded but not installed.

External Debian applications declare their official GitHub source and asset
pattern in `packages/external-deb.yml`. Apply resolves the newest non-draft,
non-prerelease asset and verifies GitHub's published SHA-256 digest before
installation. If GitHub's releases collection is temporarily empty, resolution
falls back to the newest matching stable Git tag and its tag-specific release
metadata rather than reporting an installed package as missing.

## Apply only file-manager settings

To install the Kubuntu file managers and make Dolphin the folder and Meta+E
default without replacing other live KDE settings:

```bash
dot apply --profile kubuntu-desktop --tags file-manager
```

Use `kubuntu-laptop` on a laptop. This targeted apply backs up and updates only
the file-manager keys and launcher, and removes retired window-hiding rules
for Bitwarden and file managers. Unrelated KDE drift remains
available for review with `dot diff kde`; a full apply still protects it.
Full KDE and targeted file-manager applies also enable Dolphin text previews,
preserving existing previewer selections. Reopen Dolphin after a setting change
to load it. Text previews cover recognized text formats such as CSV, Markdown,
JSON, scripts, and configuration files.

File-manager packages install without APT's optional recommended packages,
keeping Nautilus's recommendations from pulling in another desktop and login
manager on Kubuntu.

Both Kubuntu profiles also merge **NAS** (`smb://truenas-scale/`) and
**Desktop (SSH)** (`sftp://dovie@dovie-desktop-linux/home/dovie/`) into Dolphin's
Places sidebar. The NAS entry lists its SMB shares; the desktop entry browses
Dovie's home over SFTP. Connections open on demand and use normal Dolphin/KDE
Wallet SMB authentication or the existing Bitwarden SSH agent. No credentials
are stored in the tracked connection definitions.

Full, KDE, config, and targeted file-manager applies back up and merge the
Places file, preserving existing bookmarks, labels, icons, and ordering.
`dot doctor` checks the entries locally; successful network access still
requires reachable hosts and authentication. If SMB authentication hangs, run
`scripts/desktop-wallet` and unlock `kdewallet` in KWalletManager if needed.

## Version policy

Machine-level programs follow the latest stable release offered by their
declared provider. Version numbers and mutable installer checksums are not
committed merely to freeze a workstation:

- A package apply installs and reconciles the packages declared by the selected
  profile.
- Bitwarden Desktop and Obsidian resolve their latest matching stable GitHub
  release dynamically.
- ChatGPT Desktop with Codex follows OpenAI's signed stable APT repository.
- Codex and Vite+ use their official stable channels and supported updaters.
- `git-sync` follows its maintained upstream `master` branch because the
  project does not publish releases; dotfiles records the installed revision
  and replaces it only after downloading and syntax-checking the new script.
- Windows remains inventory-only, so dotfiles reports rather than changes its
  application versions.

Project lockfiles, `.node-version`, language runtime constraints, and explicit
compatibility bounds are still valid pins. Those make a project repeatable;
they do not freeze the general-purpose workstation.

Update every installed system package and application supported by the profile:

```bash
dot update --profile kubuntu-laptop
dot update --profile kubuntu-laptop --check
dot update --profile kubuntu-laptop --system
dot update --profile kubuntu-laptop --apps
```

On Kubuntu, the shorter `dot update` form infers the `kubuntu-laptop` profile.
WSL requires an explicit personal or work profile because both are valid there.

The same scopes are available under **Update** in the fzf command palette.
**Update everything** updates all installed APT packages, all Snaps, all
Homebrew formulae, managed external Debian applications, Tmux plugins, Codex,
Vite+, git-sync, InputActions, Neovim plugins, and curated Mason language tools. A
package-manager transaction already in progress causes an actionable refusal
instead of competing for native locks.

The application update also installs any managed Homebrew formulae newly added
to the active profile, keeping a previously configured workstation reconciled
with the current package manifest.

## Running programs after package updates

Package installation and activation are separate steps. An update can leave an
old executable or shared library loaded, even when its background service has
restarted. This happened with the Tailscale tray on October 2, 2026.

Linux package and application applies now audit running processes after their
tasks and handlers. The report lists replaced executables, deleted shared-library
mappings, unreadable processes, and the system reboot marker. Tailscale's active
stale tray is refreshed automatically; Codex retains its targeted server refresh.
Other desktop apps should be reopened after saving work. Service restarts need
review of active containers and remote sessions; use a reboot when appropriate.

This is a detection check, not proof that all running code is current: overwritten
files, interpreted code, plugins, and bundled assets may not produce deleted
mappings. Outside-`dot` updates do not run this audit. Run it manually with
`python3 scripts/audit-updated-processes.py`; without administrator access,
unreadable processes are reported as an explicit coverage limit.

Managed package updates also check KRdp for replaced executables and shared
libraries. There is no periodic KRdp polling. The update hook refreshes only
the verified, already-running KRdp service with an idle Plasma session; active
remote viewing and pending display preparation defer refresh. Inactive services
are not started, and unknown or unreadable state prevents refresh. Updates
outside `dot` require a manual inspection. Settings and credentials are preserved.

Inspect KRdp without changing anything using
`python3 scripts/refresh-krdp --check`. `--refresh` applies the idle refresh rule.
`dot doctor --profile kubuntu-desktop` checks the Plasma session, loaded code,
and private listener separately. These checks cannot prove a
successful password login or visible video; a client connection still verifies
those. NoMachine and key-only SSH remain separate recovery paths.

## Automatic repository sync

Before a `dot` command or the command palette starts, the CLI fetches the
current dotfiles branch's configured upstream. If remote commits are missing,
it attempts a fast-forward-only pull and restarts the updated CLI with the
same arguments. Nested invocations share the startup check; help stays offline.

Fetch and pull operations have a 15-second timeout and do not request terminal
credentials. An unavailable remote, missing upstream, detached HEAD, or failed
pull produces a warning and the requested command continues with the local
checkout. Startup updates never merge divergent branches or stash local edits;
Git preserves local changes and refuses a pull that would overwrite them.

## Git sync

`g sync` is `git sync`: Git discovers the managed `git-sync` executable on
`PATH`, commits ordinary local changes, fetches, integrates a safe
non-divergent upstream update, and pushes. The primary `master` and `main`
branches opt in by default and include new files, preserving the historical
workflow. Other branches refuse automatic mutation unless the repository opts
in explicitly or `git sync -s` is used. Install, repair, or update only this
utility with:

```bash
dot apply --profile kubuntu-laptop --tags git
```

Because sync creates a normal signed commit, the Bitwarden SSH agent must be
available whenever the repository's signing policy requires it. Conflicts,
detached HEADs, and other non-routine states are rejected for manual review.

## Interactive command palette

Run `dot` anywhere to open the main interface. Each FZF row has an action name
on the left and a plain-language description on the right. Type to filter,
press Enter to open or run an item, and press Escape to return one level. The
active profile appears in the prompt and can be switched from the main menu.

The palette exposes the complete routine interface:

- updates, from the whole machine down to one provider or tool;
- full and tagged apply or repair operations;
- KDE save, selective capture, drift review, apply, and rollback;
- Neovim tests, plugin checks and updates, Mason tools, repair, and rollback;
- repository sync, package manifests, Tailscale, Docker, Codex, Vite+, and
  gestures;
- doctor, validation, failed-service, and Git diagnostics;
- device identity, bootstrap, Bitwarden secret provisioning, and repository
  restoration.

The explicit command-line forms remain available for scripts and remote work.

### Neovim plugins

Normal application updates include Neovim plugins:

```bash
dot nvim status --profile kubuntu-laptop
dot nvim update --profile kubuntu-laptop --check
dot nvim update --profile kubuntu-laptop
dot nvim tools --profile kubuntu-laptop
```

The update never experiments in the live editor. It copies the configuration
and lockfile into isolated XDG directories, updates that candidate, checks Lua
formatting, and runs the headless smoke test. Only a passing candidate replaces
the repository lockfile. The live plugins are then restored to that exact lock,
the complete dotfiles validation suite runs, and a personal profile creates a
signed lockfile-only commit and pushes it.

The command refuses to publish if the dotfiles worktree is dirty or its branch
is not synchronized with upstream. A work WSL profile consumes the committed
lock but never publishes plugin changes. Every promoted update prints a
rollback ID:

```bash
dot nvim rollback RUN_ID --profile kubuntu-laptop
```

`dot nvim tools` upgrades the curated Mason-managed language servers,
formatters, and linters, then runs the same headless smoke test. Rollback
restores the previous lock, reconciles and retests the live plugins,
then commits and pushes the result. Plugin source and Mason packages remain
machine-local under Neovim's standard data directory.

To change the editor configuration itself, edit `config/nvim`, run
`dot nvim status`, and commit the reviewed configuration normally. Apply only
the managed link with:

```bash
dot apply --profile kubuntu-laptop --tags nvim
```

Docker Engine, Compose, and Buildx advance through Docker's official stable APT
repository during the same update. To apply or repair only Docker:

```bash
dot apply --profile kubuntu-laptop --tags docker
```

Use the matching WSL profile name inside WSL. The Docker role is idempotent and
does not remove `/var/lib/docker`, images, containers, volumes, or `/etc/docker`.

Kubuntu uses zram and `systemd-oomd` to remain interactive under memory
pressure. Apply or repair that policy without changing unrelated desktop
configuration:

```bash
dot apply --profile kubuntu-laptop --tags memory
dot doctor --profile kubuntu-laptop
```

The active zram device should appear ahead of the disk swap in `swapon --show`.
`oomctl` shows the user slice monitored for both swap exhaustion and sustained
memory pressure.

The Kubuntu setup also persists the increased inotify watch capacity. Apply or
repair only that setting with:

```bash
dot apply --profile kubuntu-laptop --tags inotify
```

Tailscale advances through its official stable APT repository during normal
Kubuntu applies and updates. Install or repair only that subsystem with:

```bash
dot apply --profile kubuntu-laptop --tags tailscale
```

The first apply enables `tailscaled` but deliberately stops short of joining a
tailnet. Enroll this physical machine once with `sudo tailscale up`; later
applies preserve its local node identity. Do not run the Linux client inside
either WSL profile when the Windows host client is active.

Tmux uses `~/.config/tmux/tmux.conf`, linked to the authoritative repository
copy. TPM and configured plugins are installed and updated from their upstream
default branches by `dot apply` and `dot update`. Apply only this subsystem with:

```bash
dot apply --profile kubuntu-laptop --tags packages,tmux
```

When tmux is used as the recovery multiplexer, it owns mouse reporting inside
Ghostty. Its managed root-table binding opens the OSC 8 hyperlink or validated
URL under Ctrl+left-click, replacing tmux's default marked-pane swap action.

Herdr uses `~/.config/herdr/config.toml`, copied from the authoritative
repository configuration so its settings UI cannot mutate the checkout. It is
started on demand with `herdr` (`t` opens tmux) and preserves the managed Ctrl-Space
prefix, split, zoom, Navi, and Alt-h/j/k/l navigation behavior. Ctrl-E creates a
workspace and Ctrl-W immediately closes the current workspace, stopping its
panes and agents without confirmation (`ui.confirm_close = false`).
The prefix shortcuts Ctrl-Space then Shift-N / Shift-D
remain available. Ctrl-Tab / Ctrl-Shift-Tab cycle workspaces on the selected
machine; Ctrl-1 through Ctrl-9 jump to a workspace by position. Ctrl-Shift-A
opens the Go To picker; press `/` there to search open terminals and agents
across connected machines. Ghostty passes these keys through to Herdr.
Ctrl-T is ignored by Ghostty and has no effect. Ctrl-Shift-T reopens the most
recently closed workspace on the selected machine/session. Repeated presses
restore earlier closures. Ghostty passes it through instead of opening a hidden
outer terminal tab. Ctrl-Space then `c` creates a
tab in the current workspace. Alt-A returns to the previously
focused pane, including a pane in another tab or workspace on the selected
machine; in a split tab it can return to another pane in that same tab.

Workspace recovery is provided by `scripts/herdr-workspace`, installed as
`dot-herdr-workspace`. The managed close shortcuts capture the current layout
before closing. On Kubuntu, the user service `dot-herdr-recovery.service`
observes existing default and named Herdr sessions, recording mouse, menu, and
API closures too. It reconnects after a server restart and never starts Herdr
or treats a disconnected session as a list of closed workspaces. Recovery
recreates tabs, split ratios, labels, working directories, and focus. Officially
reported Codex conversation IDs resume with `codex resume <id>`; ordinary
programs reopen as shells. Closing still terminates the old processes. A
conversation already open elsewhere is not started a second time. Missing
directories stop recovery before creating anything; an interrupted restore
preserves its partial workspace and history rather than retrying mutations or
creating duplicates.

History starts when this feature is enabled; it cannot reconstruct every
workspace closed before then or while its observer was unavailable. Up to 30
closed workspaces per session are stored privately under
`~/.local/state/dotfiles/herdr-recovery/` (directories 0700, files 0600), containing
only layout, labels, paths, and official Codex IDs, without terminal output,
conversation text, environment variables, or arbitrary launch commands. This
state remains local and is never committed or copied between computers.

After a full Herdr server restart, the recovery observer opens one Codex
chat picker per restored workspace with a matching idle shell. It prefers
a former Codex pane, then an idle shell in the restored layout. The picker
starts in the pane's saved directory with `crf --cwd`. Press Alt-C in the
picker to toggle between that directory and all folders, Enter to resume a
chat, or Esc to return to the shell. Plain `crf` starts with all folders.
Herdr's native agent auto-resume is disabled for all agent types. Reconnecting
to an already running server continues the existing pane processes.

`crl`, `crf`, and `cr <UUID>` report the selected ID when they start
Codex in Herdr. They check other local panes and take per-conversation
locks while resuming. A local `UserPromptSubmit` hook captures the
ID once a verified Codex pane receives a prompt, including launches where
`SessionStart` missed it. Review this hook in Codex `/hooks` if prompted.
`crl` uses the Codex index and a folder-scoped history lookup to select by
last-message time.

In an already-open client, press Ctrl-Space then `r` after
applying configuration to reload its local keybindings without stopping agents.
For deployment to both computers, install both configurations before running
`herdr server reload-config` on both hosts. A client viewing an SSH machine
ignores reload notices from inactive endpoints, so reloading only Local does
not refresh its keybindings while viewing the peer. Unbound Ctrl-Tab sequences
can reach a pane as visible escape-sequence fragments; a valid config on disk
does not prove an open client loaded it. The UI reload shortcut works on the
currently selected machine and reloads the client's local keybindings too.
These direct shortcuts are handled by Herdr rather than the program in its pane.
Apply it and
the Codex session-identity integration with:

```bash
dot apply --profile kubuntu-laptop --tags packages,herdr
```

For local and remote Codex work in the same window, each workstation saves the
other as a Herdr SSH machine. Use normal OpenSSH over Tailscale; verify
`ssh dovie@dovie-desktop-linux` from the laptop and
`ssh dovie@dovie-ideapad-linux` from the desktop first. Both hosts need a compatible
Herdr installation. Apply the appropriate profile on each computer:

```bash
# On the laptop:
dot apply --profile kubuntu-laptop --tags herdr
# On the desktop:
dot apply --profile kubuntu-desktop --tags herdr
herdr config check
herdr machine list
herdr machine status --json
```

The laptop profile enables `herdr_desktop_machine`; the desktop profile enables
`herdr_laptop_machine` instead. `config/herdr/machines.json` declares the Desktop
peer and `config/herdr/machines-laptop.json` declares the Laptop peer, including
the SSH target, sidebar label, and remote session. Provisioning and
`dot apply --tags herdr` register the profile's peer automatically through
Herdr's CLI, preserving other saved machines and avoiding duplicates. An
existing matching disabled entry is enabled. Neither profile registers itself.

Registration requires working key-only SSH, a previously trusted host key, and
a compatible remote Herdr installation. Offline or unprepared peers produce
a `DEFERRED` notice without failing setup. Once those prerequisites are ready,
rerun the apply step; `dot doctor` reports missing or disabled managed connections
without contacting the peer. `herdr machine status --json` checks live reachability.

On Kubuntu, the managed `dot-herdr-server.service` starts the default Herdr
server at graphical login with Plasma's Wayland environment. The managed
launcher directs default SSH bridges to that service and waits for its
socket. Before graphical login, peers retry until Plasma is available.
Signing out stops the default server so the next login gets a fresh display
connection. Named sessions retain Herdr's normal headless startup. If a default server
from an earlier setup is still running outside the service, save any
unfinished pane work, stop it once with `herdr server stop`, then run
`systemctl --user start dot-herdr-server.service` from the logged-in desktop.

Open Herdr normally with `herdr`. The laptop's sidebar contains Local and
Desktop; the desktop's contains Local and Laptop. Saved enabled peers connect
in the background automatically, including in already-open clients. Choose the
peer or one of its existing workspaces to continue remote work; create a workspace
there to start new work. Click Local to return to local work. With the managed
prefix, Ctrl-Space then `w` opens workspace navigation; arrows and Enter select a
workspace across connected machines. Each machine owns its own workspaces,
panes, and processes; one window can switch between them, but a split layout
belongs to one machine. The peer must be awake and online. Herdr retries after
network interruptions or sleep without stopping its remote agents; returning to
Local remains available while a peer is offline.

For a clipboard image in a remote pane, press Ctrl-V (Herdr's default
`remote_image_paste` binding). The local client reads the image and transfers it
to a temporary file on the peer, then inserts its remote path. Running
`ssh` inside a Local pane does not provide this bridge. Local Codex panes use
Codex's own clipboard support. Verify an actual image attachment in the remote
Codex prompt after setup; successful SSH and machine registration alone do not
prove the remote clipboard path works.

On native Kubuntu, **Meta+Shift+I** saves the current clipboard image as a
private PNG in a user-owned, mode-0700 `/tmp/dot-images-<uid>/` directory.
The shortcut validates and writes PNG bytes directly and converts other image
formats to PNG. It reuses existing files by content hash and recreates missing
ones on demand. Distinct images get distinct paths for chat attachments.
If the current clipboard has no image, the shortcut reads the
newest image from CopyQ’s Clipboard history, skipping text entries without
selecting or reordering items. It types that path plus a space into the focused
application. It does not press Enter or replace the clipboard. It waits for
physical modifier keys to be released before typing;
holding the shortcut for over ten seconds cancels insertion. Duplicate
activations while it is running are ignored. This is useful for local Codex panes
whose persistent server lacks desktop clipboard access. Files remain available
until system temporary-file cleanup. If neither the clipboard nor available
CopyQ history contains an image, the shortcut shows a notification.
`dot-paste-image-path --check` checks readiness without saving or typing.
Apply with `dot apply --profile <profile> --tags clipboard` on either machine.
A path on one computer is not accessible to a chat hosted on the other: use
Herdr's Ctrl-V image bridge for remote panes in either direction.

CopyQ limits newly captured data per format: 512 KiB for URI lists, 2 MiB for
HTML and RTF, 1 MiB for other text, 25 MiB for images, and 4 MiB for other
formats. Existing history is retained. The clipboard profile creates Snippets,
Prompts, and Notes once per CopyQ profile. Later applies respect edits to
those tabs.

### CopyQ during a presentation

From the dotfiles checkout, run `scripts/copyq-presentation start` on the
computer giving the talk. The history shortcuts open a separate CopyQ profile
that starts empty and shows clips copied during the presentation.

Run `scripts/copyq-presentation stop` to prepend those clips to the regular
Clipboard tab and restore the usual shortcuts. The merge verifies the order
and contents of both histories and raises the local item limit if needed.
`scripts/copyq-presentation status` reports the active mode. If a transition
is interrupted, rerun `stop` to resume it. Finish the session before reapplying
the clipboard dotfiles.

**CopyQ history encryption** is enrolled separately on each Kubuntu machine.
If setup reports a launcher update, close the picker and restart
`dot-copyq.service` before enrolling. First use
**File → Export** to save a password-protected export of every tab in a
private location. Verify it restores into a separate CopyQ profile before
changing the live history. Save the dedicated CopyQ password in Bitwarden for
recovery and enter it directly in CopyQ's **Encrypt Tabs** prompt. Enable
**Use external key store** so KWallet can supply the password at startup.
Leave the periodic password prompt disabled. Confirm the existing tabs remain
readable after a managed CopyQ restart while KDE Wallet is unlocked.

Tab encryption covers stored clipboard items. Remembered searches and
temporary PNG files live outside the encrypted tab data.

The IdeaPad uses a pinned upstream CopyQ CI AppImage with the
[Wayland clipboard crash fix](https://github.com/hluk/CopyQ/pull/3742).
The installer selects stable releases again once the latest stable tag includes
the fix. It verifies the pinned AppImage against the digest in
`config/copyq/wayland-fix-preview.json`. The cached AppImage remains usable
after the CI artifact expires. An uncached install requires an authenticated
GitHub CLI while the artifact is available.

Saved machines are Herdr-owned local state, separate from the managed
`config.toml`; do not replace the catalog during `dot apply`. The explicit
`default` session avoids accidentally targeting another remote session.
Registration prepares the remote server noninteractively during apply;
it never approves remote software installation or server replacement. If manual
Herdr setup requests replacement of a running incompatible server, inspect its
sessions first: replacement can stop its agents. Disabling
or removing a saved machine disconnects the client without stopping remote
processes. See the upstream [connecting machines guide](https://herdr.dev/docs/connecting-machines/)
and [remote access guide](https://herdr.dev/docs/persistence-remote/).

Tmux and its plugins remain installed for recovery and existing sessions.

Ghostty uses `~/.config/ghostty/config`, copied from the authoritative
repository configuration. It deliberately provides no window chrome, tabs, or
scrollbar because Herdr owns those functions. FiraCode Nerd Font Mono is resolved
from Nerd Fonts' latest stable GitHub release and checked against the release's
published SHA-256 manifest. Apply Ghostty, the font, and its configuration with:

```bash
dot apply --profile kubuntu-laptop --tags packages
```

## Browser automation

Both Kubuntu profiles install Microsoft's Playwright CLI with a locked npm
package, its matching Chromium build for headless tests, and the official skill
with its references. The Chrome Toolkit skill routes routine browser work to
Playwright and deep Chrome diagnostics to Chrome DevTools CLI. Chrome Toolkit
is the Automatic browser skill in AI Customization. It references both upstream
guides directly from the installed CLI packages. To apply just this toolchain, use
`dot apply --profile kubuntu-laptop --tags playwright-cli,chrome-devtools,ai-customization`
on the IdeaPad or select `kubuntu-desktop` on the desktop.

For a temporary development session, use
`playwright-cli -s=my-task open https://example.com --browser=chromium`. Use the
same session name for subsequent commands and run `playwright-cli -s=my-task close`
when finished.

### Signed-in Chrome profiles

1. Update Google Chrome from its Stable package feed and reopen it at a
   convenient time. Background attachment requires Chrome 158.0.8127.2 or newer.
2. Enable the [official Playwright Chrome extension](https://chromewebstore.google.com/detail/playwright-extension/mmlmfjhmonkocbjadbfplnigmagldckm)
   (0.5.0 or newer) in the intended profile. Open its popup to copy the
   extension token. Find the profile directory name under Profile Path on
   `chrome://version` if needed.
3. With KDE Wallet unlocked, run `dot playwright chrome enroll` and paste the
   token into the hidden terminal prompt. Repeat this on each machine and use
   `--profile 'Profile 1'` on these commands for a profile other than `Default`.
4. Check readiness with `dot playwright chrome status`. With a regular Chrome
   window open for the selected profile, use
   `dot playwright chrome attach --session my-task`. This opens a background tab
   in that profile. Use `playwright-cli -s=my-task detach` to release the session.

The helper checks the running browser, a regular window, the extension, and
the wallet before launching attachment. If multiple Chrome profiles are open,
close the other profile windows when convenient so the helper can verify the
target. The token remains in this machine's wallet and is passed to the CLI
only for attachment. The extension asks for interaction when selecting an
existing tab. For details, see
[Microsoft's extension documentation](https://github.com/microsoft/playwright/blob/main/packages/extension/README.md).

### Chrome DevTools CLI

The Kubuntu laptop and desktop profiles install Google's `chrome-devtools`
CLI from the `chrome-devtools-mcp` npm package. Apply just the CLI setup with
`dot apply --profile kubuntu-laptop --tags chrome-devtools` on the IdeaPad or
use `kubuntu-desktop` on the desktop. The full profiles also install Google
Chrome Stable.

```bash
chrome-devtools new_page 'https://example.com'
chrome-devtools list_pages --output-format=json
chrome-devtools stop
```

By default the CLI launches the installed Chrome in a separate browser
profile and keeps the browser available across commands. For a visible browser,
run `chrome-devtools start --headless=false` before the first browser command.
The setup does not register an MCP server or enable debugging in your usual
Chrome profile.

## Agent-driven game development

The Kubuntu workstation profiles install Blender from Ubuntu and the latest
stable official Godot 4 .NET build. The .NET editor supports both C# and
GDScript; matching export templates are installed so terminal agents can run
headless validation and scripted exports without opening the editor. Stable
`godot`, `godot4`, and `blender` commands are available on `PATH`.

Apply or update only this toolchain with:

```bash
dot apply --profile kubuntu-laptop --tags game-development
godot --version
blender --version
```

Projects should keep scenes, resources, gameplay configuration, Blender Python
scripts, and tests in source control. Give each game repository a single
validation command that imports the project and runs its tests headlessly.

## Customize touchpad gestures

The portable gesture map is `config/inputactions/config.yaml`. After editing
it, reload the running InputActions effect and check its status:

```bash
dot gestures reload
dot gestures status
```

`dot gestures reload` installs the tracked gesture file and its helper before
reloading InputActions, so it is the quick no-sudo path after editing the
repository. Three-finger vertical swipes adjust volume as the fingers move.
A socket-activated worker combines pending motion into PipeWire updates and
shows the volume indicator during the swipe.

If the volume also sticks with keyboard keys and the sound slider, follow
[the shared audio-state recovery](troubleshooting.md#volume-percentage-sticks-with-keys-slider-and-touchpad-gestures)
before changing the gesture map.

`dot update --profile kubuntu-laptop` follows the newest stable InputActions
releases and rebuilds its KWin plugin after a KWin package change. A newly
rebuilt plugin may require logging out and back in before the running
compositor can use the new binary.

The separate CIRQ touchpad jump workaround is a temporary system-level libinput
override. Apply or verify it with:

```bash
dot apply --profile kubuntu-laptop --tags touchpad
dot doctor --profile kubuntu-laptop
```

Review upstream libinput issue #1297 after libinput upgrades and retire the
override once Ubuntu contains the arrival-time fix.

The interactive `dot` palette also contains a gesture-management submenu.
InputActions intentionally retains its upstream emergency chord: hold
Backspace, Space, and Enter together for two seconds to suspend gesture
handling until the next configuration reload.

## Update captured configuration

Edit portable files in this repository directly. For a reviewed KDE change:

```bash
dot capture kde
git diff -- config/kde
./scripts/check-public-safety
dot apply --profile kubuntu-laptop
```

Never capture the complete `.config` directory.

For routine changes, open the fzf command palette:

```bash
dot
```

Choose **Save and configuration → Save changed settings**. The next fzf view lists only drifted
managed files, supports multi-selection, and shows a live Delta preview.
Choose **Save, validate, commit, and push** to finish the complete workflow.
Unrelated unstaged repository work is preserved, while an already-dirty
selected file or a non-empty Git index is rejected.

`dot save` jumps directly to the selector. `dot save spectacle` restricts it
to Spectacle preferences and keyboard shortcuts.

`dot save panel` restricts the selector to panel-adjacent KDE appearance,
KRunner, shortcuts, and the GitHub Dark appearance files. Taskbar structure and
geometry are managed by the panel-profile manifest and `dot panel`; generated
Plasma containment IDs remain host-local. Panel deployment is transactional:
dotfiles creates one backup run, applies the selected profile through Plasma's
supported live scripting API, and validates the result without restarting the
desktop shell. The successful apply prints its recovery run ID.

Panel profiles are separate from capturing panel preferences:

```bash
dot panel
dot panel list
dot panel status
dot panel save
dot panel use centered-compact
```

The complete FZF workflow is available under **Save and configuration →
Taskbar and System Tray**: validate the live taskbar, switch profiles, save the
pinned order and tray visibility choices, reapply the selected profile, or list
every profile.
Taskbar status is also available under **Diagnostics**, and profile repair is
available under **Apply and repair**. Switching writes only host-local selection
state and applies the declarative manifest through Plasma's live API. Plasma's
generated containment IDs and geometry remain host-local; taskbar structure
belongs to the manifest rather than a captured machine-specific applet file.

After experimenting in Plasma's panel editor, run `dot panel status`. A matching
result means the selected profile already describes the live taskbar. A drift
result means the intended structure must be incorporated into
`config/kde/panel-profiles.json` or the shared panel builder before it is
portable; do not capture Plasma's generated containment IDs as configuration.
Pinned-app order and System Tray visibility are the editable preferences: drag
the taskbar icons or choose which tray entries are always visible, automatic,
or always hidden, then run `dot panel save`. That command captures both live
preferences, validates the complete repository, and commits and pushes only
the panel manifest.

Running tasks, including Ghostty, are filtered to the current virtual desktop.
Middle-click sends a normal close request to an app on the taskbar. If a
window stops responding, KWin offers to terminate it after two seconds.
For a responsive app with a blocking dialog, close the dialog before
closing the main window.

An application belongs to every taskbar only when an explicit KWin
all-desktops rule opts it into that behavior.

To capture only reviewed files, repeat `--only` with allowlisted basenames:

```bash
dot capture kde --only spectaclerc --only kglobalshortcutsrc
```

`dot apply` reviews changed desktop preferences before upgrading packages or
requesting administrator access. It shows this computer's setting alongside
the dotfiles setting in plain language, then asks what to do with that file:

- **Keep** preserves local preferences and remembers the choice on this computer.
- **Use** applies the dotfiles preferences, with a backup of the replaced values.
- **Skip** leaves the file's settings for a later run and does not remember a choice.

Unrelated repository updates still apply when you keep a local preference.
Key ordering, file-dialog history, notification bookkeeping, and generated
shortcut names do not need review. A later change to either a kept preference
or its dotfiles default asks again. Without an interactive terminal, local
preferences are preserved with a warning; non-conflicting updates continue.
Source snapshots and local choices stay under `~/.local/state/dotfiles` and
are never captured into Git automatically. Existing hash-only baselines are
migrated using local Git history when it is available.

Review with `dot diff kde` and capture an intended shared preference explicitly
with `dot capture kde --only NAME`. `--force-kde` remains an intentional
repository-to-machine replacement; backups are still made.
In an interactive terminal, `dot diff kde` uses Delta as its pager; redirected
output remains a standard unified diff suitable for logs and automation.

Notification history is managed in `config/kde/.config/plasmanotifyrc`.
Low-priority notifications are included, and history is explicitly enabled for
Codex/ChatGPT, Ghostty, Chrome, and Teams. Other applications use KDE's default
of keeping notifications in history. View history using the system tray bell;
this does not provide a persistent notification log or restore past notifications.

## Maintain the lock screen

The managed lock screen is separate from SDDM and can be previewed without
locking the session:

```bash
dot lockscreen preview
```

The managed field is always visible and ready for typing. The Qt interaction
tests exercise focus, the first character, Escape, inactivity, shared display
input, and delayed PAM retries without locking or using real credentials:

```bash
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
  /usr/lib/qt6/bin/qmltestrunner -input tests/qml -o -,txt
```

These tests require the local Plasma QML modules and Qt's QML test tools. After
changing the theme, also check an actual lock/unlock and suspend/wake locally;
test mode cannot validate compositor routing or the real PAM conversation.

Apply only its shell package, private wallpaper, and two KDE configuration
files with:

```bash
dot apply --profile kubuntu-laptop --tags lockscreen
```

If a Plasma update makes the custom QML unusable, KScreenLocker falls back to
its compiled emergency UI. To deliberately return future locks to the complete
stock Plasma shell, run `dot lockscreen stock`; the command backs up
`plasmashellrc`, and the managed theme remains available for a later apply.
All three actions are also reachable under **Save and configuration** in the
fzf palette.

## Rotate a device key

Remove the named device item from Bitwarden and revoke its authentication and
signing entries from GitHub. Then run:

```bash
dot secrets sync --profile kubuntu-laptop
```

This creates and registers a new Ed25519 key. WSL and Termux should rerun the
same command to refresh their local permission-locked key.

## Validate

```bash
./tests/run
dot apply --profile kubuntu-laptop
dot apply --profile kubuntu-laptop
dot doctor --profile kubuntu-laptop
dot nvim status --profile kubuntu-laptop
./scripts/check-public-safety
```

`./tests/run` runs every independent check and returns failure if any check
fails. It discovers all `tests/test_*.py` files and includes Ansible and YAML
lint, matching the Linux CI validation step. Missing command-line validation
tools are reported as skips locally and failures in CI. Plasma QML tests run
where the desktop test modules are available. CI installs the pinned Python
tools and Ansible collections from `.github/requirements-*.txt` and
`.github/requirements-collections.yml`. To rerun selected checks, use, for example,
`./tests/run python yaml`. The Neovim check uses a temporary configuration and
restores `lazy-lock.json`; it needs network access and `tree-sitter-cli`, and
leaves the installed editor configuration unchanged. CI also runs Windows Pester
and Gitleaks separately. After pushing a CI repair, check the Actions run for the
pushed commit before treating the repair as verified.

The second apply must report zero configuration changes.

## Validation before push

`dot apply --profile PROFILE --tags git` enables this repository's tracked
`.githooks/pre-push` hook. It preserves existing custom hook setups by stopping
with an explanation instead of replacing them. For an existing checkout with
no custom hooks, set up local validation and enable the hook from the repository
root:

```bash
./tests/run setup
git config --local core.hooksPath "$PWD/.githooks"
```

Setup installs the CI-pinned Python tools and Ansible collections in
`${XDG_CACHE_HOME:-$HOME/.cache}/dotfiles/validation`. Run it again if the
requirements change. The Linux profiles provide the other tools, including
Gitleaks, ripgrep, ShellCheck, Bats, and StyLua.

The hook scans outgoing history for secrets, then runs
`./tests/run pre-push` from a temporary checkout of each distinct outgoing
commit tip. Staged, unstaged, and untracked files in the working checkout
stay out of the checks. This runs the profile and Python tests, shell checks,
Ansible and YAML lint, Neovim formatting, and the public-safety scan using the
same commands as CI. GitHub Actions still runs the full workflow, including
the Neovim smoke test and Windows tests. Use `./tests/run pre-push` directly
to check working changes before committing.

### Secret protection

Each push scans every outgoing commit, including commits that added a credential
and later removed it, new branches, annotated tags, and all refs in a multi-ref
push. Commit messages and tag annotations are scanned too. An unknown remote
base triggers a full reachable-history scan. Deleting a
ref sends no new objects. Findings are redacted. Missing Gitleaks, scanner
errors, malformed refs, and tags that cannot be scanned as commit history block
the push. Remove a secret from every outgoing commit before retrying; if it was
exposed anywhere, rotate it as well. The shared `.gitleaks.toml` extends the
default rules without repository exclusions. The gate ignores inline allow
comments and `.gitleaksignore` suppression files.

GitHub secret scanning and repository push protection are enabled for
`DovieW/dotfiles`. The pinned Gitleaks Action scans history even when an earlier
validation check fails. Local hooks can be bypassed, and GitHub push protection
covers supported patterns and permits authorized bypasses; neither guarantees
recognition of every possible secret. See
[GitHub push protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection).

## Codex Remote Control

The Kubuntu desktop and laptop profiles start Codex's native app-server daemon
from the `codex-remote-control.service` system unit. Inspect both layers with:

```bash
systemctl status codex-remote-control.service
codex app-server daemon version
```

The standalone daemon owns Remote Control on both profiles. Applying either
profile requires closing ChatGPT Desktop and hides its launcher, since the app
can register a competing server. Both profiles leave ChatGPT Desktop provisioning
disabled and exclude the app from Plasma session restore. There is no routine
owner handoff.

The unit runs `codex app-server daemon bootstrap --remote-control`. Codex owns
the control socket, daemon settings, pidfiles, and detached updater; systemd
only restores that native lifecycle after boot. Both profiles enable user
lingering so the daemon remains available after logout. The unit
also restarts after a process or cgroup failure, with bounded retries, so an OOM
kill cannot leave Remote Control offline indefinitely. On startup it reclaims
the exact non-remote fallback app-server shape that an SSH client may create
after an abrupt loss; it does not broadly terminate Codex processes.

Do not add a second raw `codex app-server --remote-control` process. Desktop
then sees no native persisted preference, attempts to connect itself, and the
OpenAI endpoint rejects it with `409 Remote app server already online`.

The official installer and stable-channel policy are stored in
`packages/codex.yml`. A normal apply installs Codex only when the managed
standalone installation is absent. Any healthy managed stable version is
accepted.

To update the standalone terminal CLI and the desktop app managed by the current
device profile:

```bash
dot codex update
```

The **Update Codex** picker action runs the same update. It shows the installed
and available versions of the standalone CLI and applicable desktop package,
using fresh release metadata and a temporary signed APT index. The plan also
shows which active processes are scheduled to restart and why. It asks once
with `[Y/n]` (Enter means Yes) when the plan includes a package change or restart,
and reminds you to save drafts before restarts. The desktop package is included
when the profile manages it **or it is already installed**. The temporary desktop
inclusion does not change the saved profile or Remote Control ownership mode.

`dot apply` and Codex update authentication automatically use a KDE password
dialog when standard input is not an interactive terminal. They recover the
current user's Plasma session environment when needed. An interactive terminal
keeps its normal text prompt. To force a dialog when an agent has a PTY that
you cannot see, use `DOTFILES_AUTH_MODE=gui`; `DOTFILES_AUTH_MODE=terminal`
requires an interactive terminal, and `auto` is the default. For example:

```sh
DOTFILES_AUTH_MODE=gui bin/dot apply --profile kubuntu-desktop --tags nomachine
```

A dialog requires an available desktop session and `kdialog`. Cancelling or a
dialog failure aborts authentication without falling back to a hidden text
prompt. Existing sudo authorization and running as root do not need a dialog
for `dot apply`. This routing applies to these dot commands; ordinary `sudo`
commands keep their own authentication behavior.

Codex update administrator authentication asks once and holds the password only in memory
for the update. It is passed to Ansible through its supported become-password
environment and to service restarts through sudo stdin, then released on success
or failure. It is never written to logs, arguments, or files. This does not rely
on sudo timestamp sharing across Ansible processes.
Terminal output shows stage progress and a short process-audit summary. Full
package/CLI output, daemon restart output, and the detailed audit are saved in a private log under
`~/.local/state/dotfiles/codex-update-*.log`. Ctrl+C at the menu pause exits the
pause without a Python traceback.

The updater restarts active Remote Control if its version differs from the
target or the managed CLI installation will change. It uses the protected system
service when active, or the native daemon otherwise, and verifies the daemon
reports the installed CLI version. It reopens an active desktop when its package
will change or the process audit detects replaced code in its process tree. It
preserves launch flags and verifies the installed executable and bundled server.
A desktop that refuses to exit is reported, never force-killed. Inactive apps and
daemons stay inactive. Settings and chat history are retained; existing terminal
Codex sessions must be exited and reopened manually. SSH proxies and unrelated
remote-access services are not broadly killed.

Use `dot codex update --yes` to show and approve the plan without prompting,
or `dot codex update --check` to show the plan and exit. Noninteractive updates
require `--yes`. Use `--profile NAME` to select a profile explicitly. The final
process audit reports replaced executables/libraries, unreadable processes and
reboot requirements. It cannot establish freshness of every plugin, interpreted
file, or bundled asset. Failed updates or readiness checks stop with an error.
The broader application updater retains its narrower stale-server refresh.

The native daemon bootstrap also runs its own detached stable-channel updater.
Run `dot doctor --profile kubuntu-laptop` to verify the boot unit, daemon,
managed executable, and persisted Remote Control preference together.

## Vite+

Vite+ follows the official stable channel declared in
`packages/vite-plus.yml`. Normal apply installs it when missing, and native
upgrades do not create configuration drift. Either command is valid:

```bash
vp upgrade
dot vite-plus update
```

`dot vite-plus update` delegates to Vite+'s stable updater when Vite+ is already
managed. The installer runs with `VP_NODE_MANAGER=no`; dotfiles owns shell
startup. `vp env setup --env-only` generates the machine-local wrapper and
completion integration without rewriting `.bashrc` or `.zshrc`.
Vite+ owns npm, pnpm, Yarn, and Bun in managed mode, choosing configured
global/default releases outside projects and honoring explicit project-level
package-manager pins. Bun-distributed global CLIs retain `~/.bun` as their
stable command location. Deno is outside Vite+'s environment scope and remains
an explicitly managed Homebrew runtime.

### DaVinci Resolve

Kubuntu profiles include the free Linux edition's runtime prerequisites and
registered-vendor installer workflow. See [DaVinci Resolve](davinci-resolve.md)
for the `davinci-resolve` tag, automated registration/download entry point,
explicit updates, and the required GPU/GUI verification. An installation-pending
message means the editor itself is still missing.

### FilmCraft

FilmCraft and its MCP-capable CLI are managed as an official external Debian
package in both Kubuntu profiles. See [FilmCraft](filmcraft.md) for launch,
updates, and the difference between a headless MCP session and the live editor
bridge.

## Local diagnostic recording

Kubuntu profiles enable the [local diagnostic recorder](diagnostics.md).
Apply with `dot apply --profile kubuntu-laptop --tags diagnostics`; check with
`dot-diagnostics health`. Use its incident exporter before changing a failing
service. Keep private bundles local unless reviewed for sharing.

## AI Customization

Open **AI Customization** from KDE on the Desktop or IdeaPad. Choose Both
computers or one workstation before editing. **Apply & Sync** applies local
changes, publishes only the customization manifest in a signed Git commit,
and checks whether the peer applied it. A user timer checks the published
branch periodically. It needs a working network and Git authentication.
An unpublished local draft pauses automatic reconciliation on that computer.

The **Config** tab shows the current computer's user `config.toml` alongside
settings from the exact installed CLI and desktop app engine schemas. It
includes unset keys, feature stages, and settings recognized by only one
engine. Hover over a setting to see the matching builds and schema details.
In setting paths, `<name>` stands for a user-named table entry and `[]` for
a list item. Opening the window or choosing **Reload** discovers the
installed versions of Codex on both workstations and their current options.
The tab caches each matching official schema and shows the ChatGPT Desktop
package version, with its bundled Codex engine version in the tooltip. If a
schema is unavailable, configured values and reported feature flags still appear.
The window opens with its last setting catalog while Codex versions and
available choices are checked in the background. Config editors use the live
choices once that check completes.
The **Description** column uses the matching release's schema and feature
registry plus the public Codex Configuration Reference. Hover for the full
description or click the cell to read the source excerpts. Descriptions
for a surrounding setting are labeled with that setting's name. Search also
matches description text.

On a computer where they use the same Codex home, the CLI and the desktop
app share the user `config.toml`. Project layers, CLI profiles, and choices
for a particular conversation can affect the settings Codex actually uses.
Settings with defined choices have dropdowns, including unset and
experimental settings. Lists with defined choices have a checkable menu.
Deprecated and removed keys disappear from the main list. The **Legacy or
unknown** filter can show values still stored in the local file.
Reasoning effort and service tier follow the selected model. Choices for
both computers require support on both. **Apply & Sync** saves managed
policies and applies staged resets. Other dropdown edits go directly to the
selected computers' user config files. Use **Open local config.toml** for
free-form values.
Desktop interface preferences are managed inside that app.

The **Skills** tab has local and plugin skill views. The **Apps** tab shows
Codex app integrations. In the plugin skill and app views, search by name,
description, or plugin, and filter by this computer's on/off state.
**MCP Servers** groups configured servers and servers supplied by plugins.
**Plugins** is for whole-plugin controls.

The integration tabs show descriptions from their skill, app, plugin, or
registry metadata. The Hooks tab describes the event using the Codex Hooks
reference. Hover for the full description or click the cell to open it.

Context measurement starts when you first open a tab that displays counts.
The last estimates for the selected computer, project, and model appear
with a **Last measured** timestamp while the measurement runs.
Use **Measure context…** to refresh the estimates or choose another computer,
project folder, or model. Leave Model empty to use the effective Codex model.
**Context size** shows
upfront and fully loaded token estimates in the integration tables. The
Instructions tab shows the effective instruction count for that project.
Click a count for the breakdown, tokenizer, and any separately counted skill
references. Click the context column header to sort by upfront size.

The **Context** tab shows the rendered startup total and, when available,
its share of the configured or reported model context window. **Overview**
breaks the total into instructions, catalogs, tool definitions, and other
rendered inputs. It also shows estimated additional context from loading
known items and a separate reference-file subtotal. **Items** lets you
search, filter, sort, and inspect the individual estimates. Plugin rows
summarize their contents. They are excluded from the additional subtotal
to avoid counting their bundled items twice.

The estimates use saved settings for a locally rendered fresh session.
Plugin estimates combine measured skills, apps, and MCP servers. A **≥**
marks a partial estimate when a component count is unavailable. Hooks show
**Varies** because their context depends on runtime output. Codex can compact
schemas when exposing tools. Tool results and conversation history vary with
use and fall outside these estimates. AI Customization installs the local
tokenizer and vocabulary. No model request is needed to count tokens.

Select an app or MCP server and choose **Tools…** to get the live tool list
from Codex and stage individual tool switches. Saved tool policies are still
shown if live discovery is unavailable. A shared edit uses the tool names
reported by this computer. Use **Edit scope** and **Apply & Sync** to apply
changes. Start a fresh Codex session after applying them.

Run `dot apply --profile kubuntu-desktop --tags ai-customization` or use
`kubuntu-laptop` on the IdeaPad. Use `dot ai status` for JSON inventory,
`dot ai preview` for the two managed instruction previews,
`dot ai apply --check` to verify the checkout's local settings, and
`dot ai sync` to reconcile the published revision. Start a fresh Codex session
to use updated defaults, instructions, skill policy, or tool enablement.

Edit shared and host settings in the window. For private personal instructions,
edit `~/.codex/AGENTS.local.md` and reconcile. A nonempty
`~/.codex/AGENTS.override.md` takes precedence in Codex and requires separate
review. Keep credentials and personal device data out of the public manifest.
The local Skills, configured MCP Servers, Plugins, and Hooks views have
Add and Remove controls. **Edit scope** determines which workstations
receive the operation. **Remove** stages a change until you choose
**Apply & Sync**. It clears matching dotfiles policies for the selected
computers and removes the entries from their local configuration. Removing
a plugin also clears its plugin MCP policies for that scope. A removal that
could not finish stays pending and can be retried with **Apply & Sync**.
The window reports failed removals by computer and entry.

Manual MCP registrations, plugin installs, folder imports, and
user hooks go directly to the selected workstations. Their definitions and
commands are stored on those computers. Use the provider's normal login
flow if it requires authentication.

Use **Add → Browse Marketplace** for skills.sh, the Official MCP Registry,
and the marketplaces configured in Codex. Choose an item and **Preview**,
use **Open in Chrome** for its listing, then **Stage install**. Apply & Sync
installs on the selected computers and reports failures by computer. A
Skills also has **Add from URL**. Paste a skills.sh listing or a GitHub
link to the skill folder or its `SKILL.md`, then preview and stage it.
GitHub links can point to the repository's default branch or a full commit SHA.

**Check for updates** uses the current edit scope. It compares installed
skills.sh pins, MCP Registry registrations with a recorded source, and
plugins with a version reported by Codex. Select an item to review the skill
file diff, registry configuration diff, or plugin metadata and component
changes. The checkbox remembers your choice for that item and target computer
in this copy of the window. Choose **Stage selected updates**, then **Apply &
Sync** to apply them. Start a fresh Codex session for the updated integrations.

For Git plugin marketplaces, refresh the catalog with Codex before checking.
App-owned plugins without a source version follow the app's update path.
Custom skills, folder imports, and CLI-provided guides follow their own
dotfiles, folder, or package updates.

Marketplace skills default to manual invocation. Dotfiles records the
source, commit, path, file checksum, invocation mode, and computer scope.
Vercel's pinned CLI fetches the files into an isolated directory. The app
keeps the reviewed files in a local cache and verifies the checksum when
restoring on either host. Review a new preview to update a pinned skill.
Use **Link from another skill** in the preview to choose a custom dotfiles
skill enabled for the selected computers. Apply & Sync adds a reference to
the generated copy of that skill. The imported guide keeps its own files and
invocation policy. Removing either skill clears the relationship for the
selected computers.

Registry previews prefer HTTPS, npm, then PyPI. Review the provider's URL,
versioned launch arguments, and advertised credential requirements. Required
values come from the selected computer's environment. When one is absent,
registration is disabled until access is ready. Provider-specific templates
and transports without an installer remain browsable through Chrome.

An imported skill is copied from a folder containing `SKILL.md` into
`~/.agents/skills`. Removing an imported or other local skill moves it to
`~/.local/state/dotfiles/ai-customization/removed-skills`. Use Apply & Sync
to add or remove the installed copy of a dotfiles skill through its scoped
policy.

The **From plugins** view under **MCP Servers** can add or remove an enablement override with
Apply & Sync. Removing an override restores the plugin's default. The
parent plugin supplies the server definition. The Codex app can recreate
its own `node_repl` registration. The Hooks tab adds handlers to
`~/.codex/hooks.json` and can remove user handlers from that file or
`~/.codex/config.toml`.

Edit custom skill sources under `config/ai-customization/skills/`, validate
the skill, and commit and push the source through dotfiles. Avoid editing the
generated copy under `~/.agents/skills`. Manual-only skills still appear for
explicit invocation, such as `$dovie-android-control`.
