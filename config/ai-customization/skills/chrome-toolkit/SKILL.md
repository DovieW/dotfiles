---
name: chrome-toolkit
description: Choose and use Playwright CLI or Chrome DevTools CLI for browser automation, authenticated workflows, UI testing, debugging, and performance analysis.
---

Use Playwright CLI for navigation, input, snapshots, screenshots, responsive checks, and routine console or network inspection. Use Chrome DevTools CLI for CPU and memory profiling, rendering, extensions, detailed networking, and advanced Chrome DevTools Protocol work. Switch tools or use both when useful. For committed tests, use the project's existing test framework.

Read the relevant upstream guide and its references from the installed CLI package:

- Playwright CLI: `~/.local/share/dotfiles/playwright-cli/current/node_modules/@playwright/cli/skills/playwright-cli/SKILL.md`.
- Chrome DevTools CLI: follow the first symlink from `~/.local/bin/chrome-devtools` with `readlink`. From the target's `bin` directory, read `../lib/node_modules/chrome-devtools-mcp/skills/chrome-devtools-cli/SKILL.md`.

## Reuse browser connections

- Before opening a browser or attaching a debugger, look for an existing session on the right machine and verify its browser and profile. Reuse its session name or connection for the task, including after switching turns. Use local session status and socket checks for discovery without connecting to Chrome.
- Use a disposable profile for development, extension testing, and reproduction. Start it only when there is no suitable isolated session. Use `playwright-cli -s=NAME open URL --browser=chromium` for headless testing and headed mode when interaction requires it.
- Use a personal profile only when the task needs its signed-in state or an installed extension. Reuse its authorized connection and target only the required tabs. Request consent before opening or replacing a personal-profile connection. Changing clients or session IDs can prompt again even when another connection is active.
- Avoid browser-wide debugger attachment in a personal profile, including raw Playwright `connectOverCDP` with automatic target attachment. Attaching the debugger can reload unloaded tabs, and attached tabs can resist discarding. If an existing connection cannot reach the target, check its status and use an isolated profile for any work that can run there. Ask before trying a new connection or changing debugging settings in the personal profile.

## Operate within the session

- Read a fresh snapshot after navigation or structural UI changes. Use screenshots when appearance matters.
- If a new personal connection is authorized, use `dot playwright chrome attach --session NAME` from the machine with that profile. The helper opens a background tab. Selecting an existing personal tab requires the user to select it through the extension. Use `dot playwright chrome status` to check Chrome, the connector, and wallet readiness if the attachment fails.
- Close disposable sessions you created when finished. Leave pre-existing personal connections running unless the user asks to disconnect. For a connection you created, use its session ID to detach just that connection when finished.
