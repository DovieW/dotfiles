# WSL browser environments

`dotfiles wsl-browser` runs inside WSL2, directly or through an existing SSH command
that lands in WSL. It uses Linux Google Chrome and the standalone
`chrome-devtools` CLI. Neither a browser server nor a Chrome debugging port is
needed. Use `bin/dotfiles` from this checkout if `dotfiles` is not on your WSL `PATH`.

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
working directory is not the project. Reusing an environment does not share
its browser sessions. Each chat gets its own named, temporary Chrome profile.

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
and appear in Chrome's native bookmarks bar when a new session starts. Existing
sessions are not restarted, and Chrome UI edits are not synced back. Use the
CLI to save changes for future sessions. Session cleanup still removes the
temporary profile, including its browsing data and sign-ins.

## Start and use a session

```bash
dotfiles wsl-browser start "$environment_id" --chat-id "$chat_id"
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
modes. Stopping and starting in a different mode loses sign-in and tabs.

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

When finished, stop the browser and its forwards unless the user asks to keep
them open. Run `stop` even if Chrome already exited so it also removes the
forward. Stop only your own session.

```bash
dotfiles wsl-browser stop "$environment_id" --chat-id "$chat_id"
```

If the workload requires an approved proxy, pass `start --proxy` with its
credential-free URL and explicit port. Check the route from the shell in WSL;
SSH may not inherit the desktop shell's proxy settings. Do not copy cookies or
profiles between sessions, or expose sign-in URLs, tokens, or auth headers.

The registry is local to the WSL user at `~/.local/state/wsl-browser/`. It
stores metadata, not browsing data or credentials. Chat IDs tell the wrapper
which session to use; they are not an access-control boundary between processes
running as the same WSL user. Only use your own chat ID. There is no cross-chat
attach command.
