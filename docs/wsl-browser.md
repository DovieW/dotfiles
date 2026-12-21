# WSL browser environments

`dotfiles wsl-browser` runs inside WSL2, directly or through an existing SSH command
that lands in WSL. It uses Linux Google Chrome and the standalone
`chrome-devtools` CLI. Persistent sessions expose an ephemeral Chrome debugging
port on WSL loopback for Playwright. Never publish or forward this port.
Use this feature only on a trusted computer. Other local processes with access
to that endpoint can control the signed-in browser. Use `bin/dotfiles` from this checkout if `dotfiles` is not on your WSL `PATH`.

The WSL Chrome and WSL SSH tunnel agent guides are managed in the
personal skills collection through Desktop Mods.
Keep host-specific setup, private runbooks, keys, and installed skill copies
outside this public repository.

## Find an environment first

```bash
dotfiles wsl-browser find --here
dotfiles wsl-browser find --path /path/to/project --query "admin portal"
dotfiles wsl-browser show "$environment_id"
```

`find` matches folders above or below the requested path and environments in the
same Git repository, including Git worktrees. Without a path filter, it
searches the whole registry. Each environment has its own ID, name,
description, folder, optional Git association, and creator chat ID and title.
`show` also reports how many sessions are running.

If there is no suitable environment, take the actual chat ID and title from
your agent host's current chat metadata. For nested chats, use the nested chat's
ID and title, not the parent session's. Don't invent another chat's ID.

```bash
dotfiles wsl-browser create --name "Admin portal checks" \
  --description "Read-only policy verification for this repository" \
  --chat-id "$chat_id" --chat-title "$chat_title"
```

Use the printed environment ID. Set `--path` explicitly when an SSH shell's
working directory is not the project. Each environment has one persistent Chrome profile.
Use the same environment for a fork that needs the same account. Choose a
different environment for a different account or trust boundary. A busy
profile requires an explicit `start --join`, including for forks. Otherwise
wait for the last participant to stop. Existing sessions from older launchers
keep their current profile and support sharing after their next normal restart.

For disposable browsing, pass `start --temporary`. This opens a separate
chat profile whose data is discarded on stop. Check `status` before closing one.

## Collaborate in one browser

Every chat identifies itself with its actual ID and a human-readable title
on first use. Repeat the title on start to update it. Running the command
without arguments opens the fzf menu. Use `list --json`, `find --domain DOMAIN
--json`, `show ID --json`, `status ID --chat-id CHAT --json`, and `doctor --json`
for automation. Configure aliases in `~/.config/dotfiles/browser.json` under
`aliases`, keyed by alias with an `environment` name or ID and a `domains` array.

```bash
dotfiles wsl-browser start "$environment_id" --join --chat-id "$chat_id" --chat-title "$chat_title"
dotfiles wsl-browser tabs "$environment_id" --chat-id "$chat_id"
dotfiles wsl-browser handoff "$environment_id" --chat-id "$chat_id" --page 2 --to "$recipient_id"
```

Joining creates a separate background tab. Relay the displayed notice to the
original chat and other listed participants yourself. Nothing is sent
automatically. Use only your tabs. Use `open` for new tabs, explicit page IDs
for shared DevTools calls, and hand off tabs only by agreement. Participants
share authentication and site data. The launcher closes only the departing
participant's tabs and forwards until the last chat stops Chrome.

## Workspaces and reusable scripts

Run `workspace ID` to prepare a private folder under `~/browser-workspaces/`.
Use `workspace ID --link PATH` before first use to adopt an existing private
directory. Files from `config/browser-workspace` and optional additions in
`~/.config/dotfiles/browser-workspace` fill missing paths. User edits survive.
Read the notes and review scripts before executing them. Keep reusable tips and
brief handoffs. Keep authentication data and secrets out of the workspace.

Install with `scripts/install-playwright-cli --ensure --system-chrome`. On a
content page, run a trusted script in the same signed-in tab.

```bash
dotfiles wsl-browser playwright "$environment_id" --chat-id "$chat_id" --page 1 \
  --script scripts/summary.mjs --input '{"selector":"h2"}'
```

Modules export an async default function receiving `{page, input}`. They run
with the full permissions of your WSL user. Do not close Chrome or access
unassigned tabs. Prefer one batch with targeted reads and readiness checks.
Use `--offset`, `--limit` (default 50) and `--fields a,b` for arrays. The
launcher saves large results or `--save` output to a private results file.
Jobs time out after 120 seconds. Review outputs before sharing.

## Maintain the bookmarks bar

```bash
dotfiles wsl-browser bookmarks list "$environment_id"
dotfiles wsl-browser bookmarks add "$environment_id" "https://example.com/docs" --title "Project docs"
dotfiles wsl-browser bookmarks remove "$environment_id" "https://example.com/docs"
```

Agents can curate stable links essential to the environment, such as project
docs or the repository home, without asking first. Adding an existing URL
renames it. Don't save temporary forwarded ports, sign-in links, or URLs
containing credentials. Bookmarks persist in the private environment registry
and seed Chrome's native bar on first profile creation. Later registry changes
apply to fresh profiles. Existing Chrome preferences and bookmarks stay intact.

## Start and use a session

```bash
dotfiles wsl-browser start "$environment_id" --chat-id "$chat_id" --chat-title "$chat_title"
dotfiles wsl-browser status "$environment_id" --chat-id "$chat_id"
dotfiles wsl-browser open "$environment_id" "http://localhost:5173/" --chat-id "$chat_id"
```

`open` switches to the requested page by default. If the startup blank tab is
the only tab, it loads the URL there rather than opening a second tab. Pass
`--background` to open a separate tab without switching the visible tab.

Use the same chat and environment IDs after reconnecting over SSH. `run` passes
tool arguments through to `chrome-devtools`; put `--chat-id` before the
environment ID for `run`. It does not accept a session override. `find`,
`create`, `show`, and `status` do not start Chrome.

`start` opens a visible WSLg window by default. Agents use `start --invisible`
for headless Chrome only when the user explicitly requests it. Use the same
mode on follow-up starts; the command won't restart a live session to switch
modes. Stopping closes tabs. Persistent profiles retain site data across
restarts, though a site can expire its session or require authentication again.

Visible persistent browsers request GNOME Libsecret and allow Chrome to offer
to save passwords after a successful login. Chrome settings, site exceptions,
and managed policies still apply. Keep the WSL keyring unlocked. Chrome can
fall back to basic storage when Libsecret is unavailable. Only save passwords
in profiles you trust all participating automation to use. Temporary and
headless sessions retain the automation defaults. Changes take effect when the
last participant stops the browser and it launches again.

New sessions launch Chrome with `--force-prefers-no-reduced-motion`, so sites
see `prefers-reduced-motion: no-preference` without changing OS settings.

The user enters their credentials and completes MFA in the WSLg window. Once
they minimize it, use background tabs and avoid selecting tabs or raising the
window unless needed.

## Forward a dev server on `dovw`

By default, `open` uses the network as seen from WSL. If the server is listening
on `dovw` instead, opt in explicitly:

```bash
dotfiles wsl-browser open "$environment_id" "http://localhost:5173/" --chat-id "$chat_id" --from dovw
```

Use an HTTP(S) URL with `localhost` or `127.0.0.1` and an explicit port. The
server must accept connections on `127.0.0.1` on `dovw`. The CLI uses the
existing, host-key-verified `dovw` SSH alias **from WSL**. It does not change the
reverse `ssh wsl` tunnel or its permissions. A separate loopback-only WSL
listener forwards to that port, and Chrome opens the rewritten URL. Relative
assets and same-origin requests use the same forward;
absolute URLs, redirects, app host checks, and TLS certificates are not rewritten.

The forward survives terminal and agent SSH disconnects. The same chat and
environment reuse it for the same remote port. `status` shows the local port
and whether the SSH forward is running; a running forward doesn't mean the
application is healthy. Use `open` again to reconnect a dropped forward.

After the entire task, including follow-up edits and review, stop the browser and its forwards unless the user asks to keep
them open. Run `stop` even if Chrome already exited so it also removes the
forward. Stop only your own session.

```bash
dotfiles wsl-browser stop "$environment_id" --chat-id "$chat_id"
```

If the workload requires an approved proxy, pass `start --proxy` with its
credential-free URL and explicit port. Check the route from the shell in WSL;
SSH may not inherit the desktop shell's proxy settings. Do not copy cookies or
profiles between sessions, or expose sign-in URLs, tokens, or auth headers.

Chrome keeps sensitive state in the private directory
`~/.local/state/wsl-browser/profile-<environment-id>/`. Keep it out of source
control and sync. Use Chrome's site data controls to clear saved sign-ins.

The registry is local to the WSL user at `~/.local/state/wsl-browser/`. It
stores metadata, not browsing data or credentials. Chat IDs tell the wrapper
which session to use; they are not an access-control boundary between processes
running as the same WSL user. Only use your own chat ID.

## Shared automation design

For repeated page reads we measured one subprocess per navigation and another
per extraction. The existing Chrome DevTools CLI also supports launching
Chrome with an ephemeral loopback port. Use its existing lifecycle and the
pinned Playwright library for batch jobs. The Kubuntu extension attaches to
regular Chrome and has a different trust model. The browser and tunnel skills
remain the entry points. No new browser, extension or service is required.
This keeps keyboard operation and visible sign-in, at the cost of trusted local
CDP access and tracking shared tabs. Revisit if browser upgrades break target
mapping or shared sessions need isolation between untrusted users.

## GitHub account checks

Run `dotfiles github doctor` before starting an authorization flow. Configure
`~/.config/dotfiles/github.json` with an `owners` object mapping repository
owners to logins and a `checks` array of owner/repository pairs. The diagnostic
checks the effective API login, each configured identity, repository access and
HTTPS Git transport. An access denial alone does not establish an SSO requirement.

`dotfiles github gh repo view OWNER/REPO` scopes the account to that command.
Existing token overrides and unmapped repositories keep their normal CLI
behavior. A Git credential helper can call `scripts/github-routing credential`
for owner-specific HTTPS sections with `useHttpPath` enabled. Never run the
credential protocol interactively or log its output. SSH aliases stay intact.
