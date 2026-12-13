# Desktop Mods integration

The machine profile installs OS packages and managed KDE, systemd, udev and
privileged helpers. It can bootstrap, update and recover without a Mods checkout,
a private token or a graphical desktop. Desktop Mods is an optional user install.

## Set up a personal Kubuntu desktop

Use an account with read access to the private releases. Run as the desktop
user. Authentication stays in GitHub CLI's existing credential store.

```bash
dotfiles mods status
dotfiles mods install --dry-run
dotfiles mods install
dotfiles mods check
mods doctor --json
```

The installer selects the latest stable Desktop tag independently of other
products. It checks the private repository, tag commit, GitHub asset digests,
checksum list, platform, embedded commit and package manifest. It verifies the
selected copy again after activation. Use `--migrate-browser` only to migrate
an already registered native host. Choose `--wsl-companion` for a CLI-only
installation in a supported WSL environment. Keep work devices off personal Git.

### Image Actions on KDE

Use `dotfiles mods install --enable-palette` in the intended KDE session
to keep Image Actions ready after login. To check the shortcut and register
it when available, use the selected release's Python runtime.

```bash
release="$HOME/.local/lib/desktop-mods/current"
"$release/runtime/bin/python3" -I -B -X utf8 "$release/register-kde.py" --check
"$release/runtime/bin/python3" -I -B -X utf8 "$release/register-kde.py"
```

The default is `Meta+Alt+I`. The registration tool preserves other bindings.
Keep `Meta+Shift+I` for pasting an image path and `Meta+Shift+T` or `Meta+Shift+L`
for extracting text or asking about a screen region.

### Offline installation

On an offline machine, transfer the release archive and confirm its three pins
through a separate trusted channel. Use the version without its tag prefix,
the full Git commit and the SHA-256 digest of the archive.

```bash
dotfiles mods install --archive "$archive" --version "$version" \
    --revision "$revision" --sha256 "$sha256"
```

## Update and recover

Use `mods update --check` for available releases or `dotfiles mods check` for
an offline installation check. Neither restarts programs. `dotfiles mods update`
installs a verified stable package. `dotfiles mods repair` stages another copy
and relinks the launchers without deleting the damaged version. The selector
is `~/.local/lib/desktop-mods/current`. Use `current/install.sh --rollback`
from that directory's parent to restore the previous selection and launchers.

Only an already active, verified receiver or idle managed background process
can restart on a normal update. Save your work and reopen pending windows.
If a user session is unavailable, check the service status after login.
The process audit reports replaced executables and libraries and counts
unreadable processes. It cannot certify every interpreted script, browser
extension, plugin or running remote session. Finish active remote sessions
normally. Never force a reconnect to refresh a hook.

## Responsibilities

| Location | Responsibility |
| --- | --- |
| dotfiles | Package provisioning, machine inventory, OS bindings, sleep and power safety, privileged battery and network recording, service installation and recovery |
| Desktop Mods | Screenshot Tools, CopyQ presentation, image paths, paste, shortcut viewer, charging controls and reports, Instant Connect, network reports, session display and audio controls |
| AI Customization in Mods | Preview, approvals, personal instructions and skills, marketplace, context, synchronization and recovery |
| Personal configuration | Reviewed preferences and custom skills on approved personal devices only |

Existing systemd and KWin names remain in place. Their session commands use
a fixed list of actions in the current release. Root never launches a user's
application. `skpaste`, `luna-ocr`, `desktop-mods` and `ai-customization`
remain available after installation. The compatibility commands for Luna OCR
and Safe Keystroke Paste use the Desktop release channel. Installing the OS
profile alone never downloads these private applications.

Use `mods ai status --json`, `mods ai preview` and `mods ai apply --check`.
Review incoming instructions, permissions and executable integrations before
applying. `dotfiles ai` forwards old commands to the installed app. Keep
credentials out of all repositories. ImageGen CLI and Transcribe CLI keep
their own repositories, releases, installers and launchers.
