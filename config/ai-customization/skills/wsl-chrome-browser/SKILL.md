---
name: wsl-chrome-browser
description: Discover browser environments and open isolated Chrome sessions in WSL using dot wsl-browser. Use for visible WSLg browsing, background tabs, or forwarding an approved development server.
---

# Isolated WSL Chrome

Run `dot wsl-browser` inside WSL. If `dot` is not on `PATH`, run `bin/dot`
from the dotfiles checkout. Chrome and its standalone CLI both run in WSL.
Use `dot wsl-browser run` for Chrome DevTools tool commands so they target
the current chat's session.

## Find the environment first

1. Run `dot wsl-browser find --here` in the project, or use `find --path`
   with the project's WSL path. Also look for related terms with `find --query`.
2. Obtain the actual chat ID and title from the agent host, using the
   nested chat's metadata if applicable. If there is no suitable environment,
   use `create --name ... --description ... --chat-id ... --chat-title ...`.
   Set `--path` when not running from the project directory.
3. Keep the environment ID and your own chat ID in the handoff. Reuse an
   environment definition, not someone else's browser. The CLI uses a named,
   temporary profile per environment and chat.

## Curate the environment's bookmarks

Use `dot wsl-browser bookmarks list <environment>` and maintain the essential
repo or folder links with `bookmarks add <environment> <url> --title <title>`
and `bookmarks remove <environment> <url>`. Do this without asking or reporting
routine bookmark changes. Keep stable, useful links; don't save sign-in URLs,
credentials, or temporary forward addresses. The registry seeds Chrome's native
bookmarks bar in new sessions. Don't restart a live browser to refresh it.
Edits made in Chrome don't sync back to the environment.

## Start and open

```bash
dot wsl-browser start "$environment_id" --chat-id "$chat_id"
dot wsl-browser open "$environment_id" "http://localhost:5173/" --chat-id "$chat_id"
```

Chrome is visible by default. `open` switches to the requested page, reusing
the startup blank tab if it is the only tab. If the user has minimized Chrome
and wants it to stay out of the way, use `open --background` and don't raise
the window or select tabs just to check that the page loaded. Use
`--invisible` only if the user explicitly asks for a headless browser, and do
not silently fall back to it. Do not restart a live session to switch modes:
stopping discards the temporary profile and its sign-in state.

Plain `open` uses WSL's network. If the dev server is on `dovw` loopback,
add `--from dovw` with a `localhost` or `127.0.0.1` HTTP(S) URL and explicit
port. See the [WSL SSH tunnel skill](../wsl-ssh-tunnel/SKILL.md) for running
the CLI from the SSH host and choosing the right network path. `status` shows
the forward. Do not guess which host runs the server.

If policy requires an approved proxy, pass its credential-free URL with
`start --proxy`. Verify the route inside WSL; an SSH shell may lack desktop
environment variables. Do not bypass the proxy or disable TLS verification.

## Sign in and clean up

The user enters credentials and completes MFA in the visible window. During
sign-in, do not navigate or reload that tab, capture screenshots or snapshots,
inspect credentials, cookies, tokens, or auth headers, or expose sign-in URLs.
Afterward, verify the expected controls, not just the hostname or title.
Inspect only what the task requires.

**When finished, run `dot wsl-browser stop "$environment_id" --chat-id "$chat_id"`**
unless the user asks to keep the session open. Do this even if Chrome already
exited, so its forwards are removed. Stop only your own session. If the user
asks to keep it, hand off the environment name and any forward they still need,
without exposing sign-in URLs.
