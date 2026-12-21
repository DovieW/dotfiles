# Coding tools · personal decisions

Review the shortcuts, behavior and setup you want on your machines. Use **Codex as the reference** and record a different answer for OpenCode, Copilot CLI or Rex when the same action would do something different. Model choice, reasoning defaults, context limits and pricing are outside this review. The keys that control those features are included.

**Leave a decision blank to make no change.** This file is a worksheet. Nothing reads its answers at startup, during installation or when you run Mods. A blank cell neither configures a new value nor clears an existing one. The “Consider” column has no effect. A later implementation should touch only the answers you explicitly request.

- Write `keep` to record that you want the current behavior. Write a concrete value or action for a change, for example `OpenCode only — use Alt+S`.
- Write `inherit` to remove a specific override and take the parent's value. Write `unmanage` to stop publishing a preference while keeping its current user file value. Write `clear native key` to delete that key and let the app choose. A second writer or a parent profile can still put a value back.
- Use `off` for an explicit disabled state and `unbind` to release a key. A JSON `null` in a native profile entry **deletes** a setting. An empty Rex binding **unmaps** the action. Those are both deliberate changes.
- Put reusable decisions here. Keep employer details, private paths, custom instructions, accounts and exceptions in a private companion keyed by the same IDs. Use one ID per answer in conversation, for example `3.04 keep, 3.25 Copilot 1000`.

| Start here | What you decide |
|---|---|
| [Which file wins](#which-file-wins) | Where each preference originates, where it lands, what else can change it |
| [3](#3-keyboard-and-prompt-editing) | Movement, history, stash, editing and clipboard |
| [4](#4-working-with-an-agent) | Steering, queues, interrupts, undo, interactive questions |
| [5](#5-appearance-and-information) | Timeline, status, theme, notifications, accessibility |
| [6](#6-sessions-and-workspaces) | Launch, resume, folders, search, persistence |
| [7](#7-instructions-and-discovery) | Global rules, project guidance, memory |
| [8](#8-skills-plugins-and-mcp) | Discovery, installation, tools, hooks |
| [9](#9-subagents-and-orchestration) | Delegation, isolation and collaboration |
| [10](#10-permissions-and-execution) | Access, approvals, trust, shell and rollback |
| [11](#11-accounts-and-networking) | Sign-in, proxy, browser, web and GitHub |
| [12](#12-rex-and-terminal-behavior) | Key interception, images, layouts and reconnecting |
| [13](#13-performance-and-maintenance) | Updates, activation, responsiveness, retention |
| [14](#14-dotfiles-and-mods) | Shared source, overrides, publishing and recovery |
| [Exact profile keys](#exact-profile-keys) | Look up a native key, its assigned value and its source layer |

## Which file wins

This review describes the **opt-in personal source**. It is suitable for a Kubuntu desktop, Kubuntu laptop and personal WSL. There was no live Kubuntu inspection or deployment. “Unmanaged” means this profile sets no value. A native default, another installer, environment, project, policy or previously saved value may still determine what you see.

### Edit the source

In the paths below, `<dotfiles>` is the root of this checkout. `<mods>` is the root of [DovieW/mods](https://github.com/DovieW/mods). `~` is the home of the user **running the tool**. A Windows Git Bash home and a Linux home have separate files. Inside source maps, `A → B` means A supplies B. The maps describe locations and keys, not commands to paste into a shell.

```text
<mods>/apps/desktop/mods/ai-customization/
  README.md
  scripts/personal.json             shared defaults, shortcuts and human-readable key guide
  scripts/agent_profiles.py         resolver, file adapters, menu, preview and rollback
  scripts/ai-customization          separate personal Codex publisher
  scripts/workstation.py            resolves its private or local store

<dotfiles>/
  profiles/common-linux.yml         common install selection
  profiles/kubuntu-desktop.yml      desktop selection
  profiles/kubuntu-laptop.yml       laptop selection
  profiles/wsl-personal.yml         personal WSL selection
  profiles/windows-host.yml         Windows host selection
  packages/codex.yml                Codex package selection
  bin/dotfiles                      provisioning entry point
  scripts/install-codex             CLI installation
  scripts/configure-codex           four Codex preferences during setup
  config/shell/                     interactive commands and session pickers
  config/rex/keybindings.json       seven Rex client actions
  config/herdr/                     workspace navigation and recovery
  bin/upgrade-ai                    manual maintenance entry point

Local inputs
  MODS_AI_PROFILES   → ~/.config/mods/agents.json unless overridden
  MODS_AI_HOST       → local unless set to kubuntu-desktop, kubuntu-laptop, wsl-personal, etc.
  DOTFILES_ROOT      → shell helper checkout
```

The personal defaults are bundled with Mods. A missing local manifest resolves to an empty shared profile. A local manifest must opt into the bundle with `"inherits": "personal"`, or a preview must point at `scripts/personal.json` explicitly. Opting in also includes unattended access. Review section 10 before adopting a profile. Editing the public source alone does not update installed copies.

**Kubuntu has a second writer.** Both Kubuntu provisioning profiles select headless Codex Remote Control. When the Codex or configuration step is selected, `bin/dotfiles` calls `scripts/configure-codex` to set access, approvals, default-mode questions and the fast-mode shortcut. That can write those keys even without a local Mods manifest. Personal WSL provisions the standalone CLI separately. See sections 10, 11 and 14 when changing one of those four preferences.

```text
1  personal.json → base [personal]
   personal.extends → common → unattended → shortcuts → short-context
2  local manifest base, in order
3  explicitly requested --profile entries, in order
4  profiles["host/<host-id>"]
5  profiles["tool/<codex|opencode|copilot>"]
6  profiles["<host-id>/<tool>"]
7  profiles["project/<absolute-directory>"]   preview only
8  profiles.session                            highest manifest layer when present

Map shared settings to each tool, then apply that tool's native keys.
Finally the app can apply its own policy, project files, CLI flags and session state.
```

Parents run before children, once per resolution. Duplicate bundled profile names and inheritance cycles are rejected. Objects merge recursively. Lists replace unless the override chooses `$list` with `append` or `remove` and an `items` list. A native tool key wins over a mapped shared preference, even if the shared preference came from a later layer. `shortcutGuide` describes behavior. It never binds a key.

### Check the actual files

These are the adapter destinations. Both the source and destination matter. For example, changing a shell alias alone leaves an app’s user settings in place.

```text
Codex
  CODEX_CONFIG_FILE → otherwise $CODEX_HOME/config.toml → otherwise ~/.codex/config.toml
  $CODEX_HOME/AGENTS.md                                    default ~/.codex/AGENTS.md
  codex.tui/keymap/composer/queue → [tui.keymap.composer] queue

OpenCode
  $XDG_CONFIG_HOME/opencode/                               default ~/.config/opencode/
  opencode.json if present, otherwise opencode.jsonc        providers, permissions, MCP
  cli.json                                                 interface, keybinds and tabs
  AGENTS.md                                                instructions
  opencode.cli.keybinds/prompt.queue → cli.json → keybinds["prompt.queue"]

Copilot CLI
  $COPILOT_HOME/                                           default ~/.copilot/
  settings.json                                            behavior, footer and permissions
  mcp-config.json                                          external servers
  copilot-instructions.md                                  instructions
  config.json                                              client state including sign-in and trust
  copilot.mcp.mcpServers/<name> → mcp-config.json → mcpServers.<name>

Shared skill entry point
  ~/.agents/skills/<name>/SKILL.md

Rex client on Windows
  %LOCALAPPDATA%\Superlogical\Rex\config.ini                [keybinds] and other native preferences
  %APPDATA%\rex\init.lua                                   optional host declarations
```

A slash separates nested fields in a Mods key. The prefixes `cli.` and `mcp.` choose a second file. Dots inside `prompt.queue` and other binding names are literal. Managed instruction sections live between `<!-- mods:begin -->` and `<!-- mods:end -->`. Keep unrelated text outside those markers. Keep tokens, login state, secret environment files, backups and transcripts out of version control.

### Read-only checks

Run these in an interactive shell with a version of Mods that includes `ai-custom`. The first group checks your **selected** local manifest. The final command previews the personal source directly when run from the customization directory. These commands do not apply settings. Keep detailed output local.

```sh
mods ai-custom status --json
mods ai-custom keys
mods ai-custom skills
mods ai-custom instructions
mods ai-custom preview

# From <mods>/apps/desktop/mods/ai-customization
mods ai-custom preview --host kubuntu-desktop --file scripts/personal.json
```

Status compares managed values with user files. It cannot prove which flags a running process inherited. Check the executable and shell command with `type -a c oc cop codex opencode copilot rex`. Compare a new throwaway chat with an old one before diagnosing drift. A running UI, background service and package can each be on a different version.

## 3. Keyboard and prompt editing

Read key combinations as simultaneous unless separated by “then”. OpenCode's leader in the supplied guide is **Ctrl+X**. Modified keys depend on the terminal and client. Copilot CLI's input help reports fixed bindings and an optional Vim mode. It has no general settings-file keymap in the reviewed version. Avoid a terminal-wide rewrite that changes behavior in the other two apps.

```text
<mods>/apps/desktop/mods/ai-customization/scripts/personal.json
  profiles.shortcuts.codex     → ~/.codex/config.toml → [tui.keymap.*]
  profiles.shortcuts.opencode  → ~/.config/opencode/cli.json → keybinds
  profiles.common.opencode     → ~/.config/opencode/cli.json → prompt
  profiles.common.copilot      → ~/.copilot/settings.json
  shortcutGuide                → mods ai-custom keys (reference only)
<dotfiles>/config/rex/keybindings.json → Rex [keybinds] before any terminal app
<dotfiles>/config/shell/{bashrc,zshrc,common.sh,git-bash.sh} → shell and editor environment
~/.copilot/command-history-state.json → local history, never sync this file
```

| ID | Action | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 3.01 | Editing style | OpenCode explicitly restores Emacs motions. Codex is the reference. Copilot offers `editorMode`. | Keep ordinary editing. Vim changes movement and escape behavior. | |
| 3.02 | Line start | Ctrl+A or Home in OpenCode, `input.line.home`. Ctrl+A in Codex. | Test a wrapped line and a real newline separately. | |
| 3.03 | Line end | Ctrl+E or End in OpenCode, `input.line.end`. Ctrl+E in Codex. | Keep Rex from intercepting Ctrl+E. | |
| 3.04 | One character | Ctrl+B/F and Left/Right, `input.move.left/right` in OpenCode. | Preserve arrow keys alongside Emacs keys. | |
| 3.05 | Vertical motion | Ctrl+P/N and Up/Down, `input.move.up/down` in OpenCode. | Check whether crossing a boundary recalls history. | |
| 3.06 | Move by word | Alt+B/F and Alt or Ctrl with Left/Right in OpenCode. | Keep alternatives for terminals that translate Alt. | |
| 3.07 | Delete to line start | OpenCode `input.delete.to.line.start` = Ctrl+U. | Match Codex. Test multiline input. | |
| 3.08 | Delete to line end | OpenCode `input.delete.to.line.end` = Ctrl+K. | Verify whether a second press joins lines. | |
| 3.09 | Delete previous word | OpenCode Ctrl+W, Ctrl+Backspace, Alt+Backspace, Ctrl+Alt+H. | Keep Ctrl+W free in Rex. | |
| 3.10 | Delete next word | OpenCode Alt+D, Alt+Delete, Ctrl+Delete. | Check Alt+D against the desktop. | |
| 3.11 | Backspace | OpenCode Backspace, Shift+Backspace and Ctrl+H. | Keep native key repeat and Unicode deletion. | |
| 3.12 | Delete forward | OpenCode Delete, Shift+Delete, Ctrl+D. | Ctrl+D may exit an empty composer or shell. | |
| 3.13 | Vertical selection | OpenCode Ctrl+Shift+Up/Down. | Keep Shift+Up/Down for effort or variants. | |
| 3.14 | Select left | OpenCode Super+Shift+Left. | Test Linux desktop interception. Leave Shift+Left for the queue. | |
| 3.15 | Select right or by word | No additional shared mapping. | Pick nonconflicting keys only after checking terminal delivery. | |
| 3.16 | Multiline input | Ctrl+J works across the three guides. Copilot also supports Alt/Shift+Enter. | Prefer Ctrl+J as the portable fallback. Ctrl+Enter means different things by app. | |
| 3.17 | External editor | Ctrl+G across the three. OpenCode also has leader then E. | Choose `VISUAL` and `EDITOR` deliberately. A GUI editor needs a wait flag. | |
| 3.18 | Undo a draft edit | Codex F7 or Alt+Z, Windows Ctrl+Z. OpenCode F7, Ctrl+minus, Super+Z. | Keep F7. No confirmed Copilot equivalent. | |
| 3.19 | Redo a draft edit | Codex Shift+F7. OpenCode Shift+F7, Ctrl+period, Super+Shift+Z. | Keep separate from rewinding a conversation. | |
| 3.20 | Set aside unsent text | Codex Ctrl+C once **while idle**, then Up to recall. OpenCode and Copilot Ctrl+S. | Test with a disposable draft. Ctrl+C during work can cancel it. | |
| 3.21 | Restore a stash | OpenCode Alt+S pops one, Alt+L lists. In Copilot press Ctrl+S on an empty prompt. | Copilot keeps one plain draft. Do not rely on it for attachments or compact pastes. | |
| 3.22 | Ctrl+S conflict | Codex can use Ctrl+S to move forward in history. Other apps use it to stash. | Keep this difference visible. Check terminal flow control if output freezes. | |
| 3.23 | Browse history | Up/Down across the apps, with cursor-position exceptions. | Preserve multiline movement before crossing into earlier prompts. | |
| 3.24 | Search history | Codex and Copilot Ctrl+R. In Copilot Esc keeps the match for editing and Enter runs it. | Prefer editing before sending. No equivalent OpenCode remap here. | |
| 3.25 | Copilot history size | `commandHistoryMaxSize` unmanaged. Reviewed help gives 50 by default per Copilot home. | 1,000 for deeper recall, or keep 50 for less local retention. | |
| 3.26 | Long paste display | OpenCode `prompt.paste=compact`. Copilot `compactPaste=true`. | Keep compact previews or expand for easier inspection. | |
| 3.27 | Image preview in prompt | OpenCode `prompt.image_preview=true`. | Verify the correct attachment before sending. | |
| 3.28 | Image paste | Rex gives terminal paste three bindings. See 12.07. | Test clipboard image versus a pasted path on each host. | |
| 3.29 | Yank deleted text | No managed cross-tool kill ring. | Test native Ctrl+Y before remapping. Some clients use it for plan editing. | |
| 3.30 | Keyboard protocol | No managed terminal-wide translation. | Check Shift, Alt, Super and enhanced key support before changing an app. | |

## 4. Working with an agent

**A queued follow-up, an unread steering message, a draft and a completed turn have different recovery actions.** Test with a harmless local prompt. In Copilot, interrupting to drop the entire queue also stops the current turn.

```text
<mods>/apps/desktop/mods/ai-customization/scripts/personal.json
  profiles.shortcuts.codex
    tui/keymap/composer/queue
    tui/keymap/chat/edit_queued_message
    tui/keymap/chat/increase_reasoning_effort
    tui/keymap/chat/decrease_reasoning_effort
  profiles.shortcuts.opencode → cli.keybinds
    prompt.queue          session.queued_prompts
    variant.cycle         variant.list             session.background
  profiles.common.codex → features/default_mode_request_user_input
                       → tui/keymap/global/toggle_fast_mode
  profiles.common.copilot → defaultMode
<dotfiles>/scripts/configure-codex → ~/.codex/config.toml → [features], [tui.keymap.global]
~/.config/opencode/cli.json → keybinds
~/.copilot/settings.json → mode preferences
copilot help input → installed Copilot semantics
```

| ID | Action | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 4.01 | Submit while idle | Enter sends a normal prompt. | Keep newline separate. | |
| 4.02 | Steer the active turn | Enter is the steering gesture in the shared guide. Copilot reads it before its next request where supported. | Keep Enter for corrections that should affect current work. | |
| 4.03 | Queue the next turn | Codex Tab. OpenCode Tab or leader then Enter. | Keep Tab explicit when completion is closed. | |
| 4.04 | Copilot queue exception | Ctrl+Q or Ctrl+Enter under the Kitty protocol. Tab has other native uses. | Keep a separate hint. Ctrl+Q is **not** the personal Codex queue binding. | |
| 4.05 | Edit or inspect queued prompts | Codex Shift+Left or Alt+Up edits a queued message. OpenCode also offers leader then Q to open its queue. | Keep the common entry gesture. Inspect before removing an item. | |
| 4.06 | Retract a Copilot steer | Up at an empty prompt can take back an **unread local steer** outside shell mode. | A queued item is different. No verified remove-one-queued-item binding in the reviewed build. | |
| 4.07 | Stop and discard a Copilot queue | Ctrl+C during work stops the turn and drops the queue. | Use only when losing every queued follow-up is acceptable. | |
| 4.08 | Stop and send the Copilot queue | Esc twice during work stops the turn and **sends** the queue. | Keep this warning adjacent to the undo guide. Never use it to discard a queue. | |
| 4.09 | Cancel current work | Escape and Ctrl+C are state-sensitive across clients, dialogs and shells. | Check the running footer first. Avoid one unconditional global cancel key. | |
| 4.10 | Revisit a completed turn | Idle double Esc in Codex. OpenCode leader then U/R for undo/redo. Copilot `/rewind` or idle double Esc. | Check file changes first. Rewinding can affect the working tree. | |
| 4.11 | Confirm a rewind | No shared bypass. Copilot exposes version-dependent undo settings. | Prefer confirmation for file-changing undo even when tool approvals are disabled. | |
| 4.12 | Increase effort | Codex Shift+Up or Alt+period. OpenCode cycles variants. | Keep the keys. A cycle may wrap to a lower variant. | |
| 4.13 | Decrease effort | Codex Shift+Down or Alt+comma. OpenCode Shift+Down or leader then V opens a list. | Retain the list until a true previous-variant action is verified. | |
| 4.14 | Copilot effort shortcut | The guide uses `/model` then Left/Right. | Keep this documented separately. No provider or default change. | |
| 4.15 | Fast-mode toggle | Codex Alt+Shift+F in the profile **and** setup helper. | Keep both writers consistent or remove one. No shared equivalent. | |
| 4.16 | Clarifying questions | Codex `features.default_mode_request_user_input=false` in two places. | Decide whether to allow a structured question dialog in default mode. Text questions remain possible. | |
| 4.17 | Starting interaction mode | Copilot `defaultMode=interactive`. No shared instruction forces planning first. | Choose interactive, plan-first for larger tasks, or a per-session choice. | |
| 4.18 | Continue autonomously | No shared persistence toggle for autopilot. | Decide whether a long-running mode should reset after a turn. | |
| 4.19 | Switching between plan and execution | No common key forced. | Use native modes or an explicit instruction about when approval of a plan is needed. | |
| 4.20 | Background a session | OpenCode leader then J. | Keep separate from stopping the task. Require visible completion status. | |
| 4.21 | Send during a dialog | Some clients queue commands or defer steers during prompts. | Decide whether the guide should include remote-session exceptions. | |
| 4.22 | Progress reports | No shared interval or verbosity rule. | Ask for milestones, immediate blockers and a final verification summary. | |
| 4.23 | Interrupt recovery | No global send-again behavior. | Keep unsent input private. Avoid duplicate submissions after a reconnect. | |

## 5. Appearance and information

```text
<mods>/apps/desktop/mods/ai-customization/scripts/personal.json
  profiles.common.settings.theme → OpenCode cli.theme/name, Copilot theme
  profiles.common.settings.show_reasoning → OpenCode cli.session/thinking, Copilot showReasoning
  profiles.common.codex → ~/.codex/config.toml → [tui]
  profiles.common.opencode → ~/.config/opencode/cli.json → session, prompt, tabs, attention
  profiles.common.copilot → ~/.copilot/settings.json → footer and display fields
  profiles.shortcuts.copilot → timelineExpansion
  profiles.shortcuts.codex → tui/keymap/global/open_transcript
  profiles.shortcuts.opencode → cli.keybinds

Current Codex status_line, in source order
  model-with-reasoning  current-dir  thread-name  project-name  git-branch
  branch-changes  run-state  permissions  approval-mode  context-remaining
  context-used  weekly-limit  codex-version  context-window-size  used-tokens
  total-input-tokens  total-output-tokens  thread-credits  estimated-thread-cost
  thread-id  daybreak  thread-title  task-progress
```

This is a display inventory. Rearranging a field does not change service limits. The adapter does not map the shared theme or reasoning-display keys to Codex. “Reasoning” below means information the client can display.

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 5.01 | Theme | GitHub in OpenCode and Copilot. Codex has no shared theme mapping. | Match contrast across all three with native settings where available. | |
| 5.02 | Light and dark | No shared mode override. | Follow the terminal or fix dark mode per device. | |
| 5.03 | Reasoning display | OpenCode `session.thinking=show`. Copilot `showReasoning=true`. | Keep visible, collapse, or hide where supported. | |
| 5.04 | Codex detail | `tui.collapse_turn_details=true`. | Default to a compact result and expand on demand. | |
| 5.05 | OpenCode verbosity | `session.verbosity=low`. Alt+R or Alt+O cycles detail. | Keep low or show more tool output while debugging. | |
| 5.06 | OpenCode grouping | `session.grouping=auto`. | Compare grouped commands with strict chronological display. | |
| 5.07 | Copilot timeline | `timelineExpansion=groups`. Ctrl+O cycles detail. | Compare groups and collapsed. Do not mistake Ctrl+O for copy here. | |
| 5.08 | Transcript and timeline | Codex Ctrl+T or Alt+T. OpenCode adds leader then G. | Keep shared access. A jump list and a full transcript have different uses. | |
| 5.09 | Raw detail | Codex Alt+R. Copilot Ctrl+X then R. OpenCode cycles detail. | Keep these discoverable without exposing full tool output by default. | |
| 5.10 | Find in session | F3 in Codex and OpenCode. OpenCode also has leader then F or Super+F. | Keep F3. Copilot has no verified equivalent here. | |
| 5.11 | First and last message | OpenCode Alt+Home and Alt+End. | Keep Home and End for editing the prompt. | |
| 5.12 | Copy last response | Codex Ctrl+O. OpenCode Ctrl+O or leader then Y. Copilot `/copy`. | Preserve client-specific differences. | |
| 5.13 | Click to copy code | No personal flag. | Enable per client if accidental copies are rare. | |
| 5.14 | Copy on selection | No personal flag. Terminal and app can both act. | Choose a single owner. Consider accidental clipboard overwrites. | |
| 5.15 | Markdown rendering | Copilot `renderMarkdown=true`. | Compare long tables, hard wraps and plain-text copy. | |
| 5.16 | Diff rendering | No shared side-by-side, wrap, whitespace or syntax-highlight rule. | Prefer unified diffs in narrow panes. Verify each installed client supports the choice. | |
| 5.17 | Time of each message | No personal timestamp key. | Enable local time where useful. Check the clock on remote hosts. | |
| 5.18 | Tool durations | No personal duration key. | Show long commands and elapsed time without expanding every tool. | |
| 5.19 | Transcript images | OpenCode `session.image_preview=true`. Copilot inline count unmanaged. | Decide whether to limit previews of older images. | |
| 5.20 | Animation | OpenCode `animations=true`. | Respect the OS accessibility preference separately. | |
| 5.21 | Scrolling | OpenCode `session.scrollbar=true` and `session.submit_scroll=keep`. | Keep your reading position or jump to the newest output. | |
| 5.22 | Notifications | OpenCode `attention.notifications=true`. No universal notifier. | Choose one notification per event. Avoid duplicating terminal bells and desktop alerts. | |
| 5.23 | Accessibility | No shared forced screen-reader, sound or reduced-motion mode. | Keep a per-device exception for assistive technology. | |
| 5.24 | Color in status | Codex `status_line_use_colors=true`. | Check both themes and non-color cues for errors. | |
| 5.25 | Identity and order | Codex shows both thread name and title. Thread ID is near the end. | Move the ID and state earlier so narrow terminals retain them. | |
| 5.26 | Repository status | Codex shows folder, project, Git branch and changes. Copilot shows directory, branch and code changes. | Keep the folder when renaming a chat. Consider hiding redundant repository text. | |
| 5.27 | Access indicators | Codex permissions and approval mode. Copilot `footer.showSandbox` and `showYolo` are true. | Keep high-access indicators visible before less urgent fields. | |
| 5.28 | Other footer fields | Copilot `showAgent`, `showContextWindow`, `showModelEffort` and `showQuota` are true. | Choose a narrow layout. This only affects visibility. | |
| 5.29 | Additional footer fields | Username, AI usage, pull requests, CI, schedules and custom fields have no shared values. | Choose each independently. Avoid showing usernames during screen sharing. | |
| 5.30 | Pane navigation | OpenCode leader then O opens its menu. Leader then P or Ctrl+Shift+P opens the palette. | Check for terminal and editor palette collisions. | |

## 6. Sessions and workspaces

```text
<dotfiles>/config/shell/
  common.sh           Linux Codex cr, crl and crf
  agents.sh           c, oc, cop, OpenCode and Copilot resume functions, Git Bash Codex resume
  agent-resume        read-only SQLite picker, local folders, optional fzf
  codex-resume-fzf    Linux Codex app-server picker and archive-aware search
  git-bash.sh         interactive Git Bash aliases, cdcyg, state root
<dotfiles>/scripts/herdr-workspace
<dotfiles>/scripts/configure-herdr
<dotfiles>/config/herdr/{config.toml,machines.json,machines-laptop.json,launcher,navigate}
<dotfiles>/config/systemd/user/dot-herdr-{server,recovery}.service

Local session indexes and state
  ~/.codex/state_5.sqlite             threads, current native schema
  ~/.codex/session_index.jsonl        local thread names where present
  ~/.codex/sessions/                  local transcripts
  ~/.copilot/session-store.db         sessions
  ~/.copilot/session-state/<id>/      per-chat state
  ~/.local/share/opencode/opencode.db session_v2 when present, otherwise session
  ~/.config/herdr/config.toml         workspace controls
  ~/.local/state/rex/                 server state when using the default Linux state root
```

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 6.01 | Start | `c` runs Codex. `oc` runs OpenCode with `--auto`. `cop` runs Copilot with `--allow-all`. | Keep the three families consistent. Review their access implications in section 10. | |
| 6.02 | Resume | `cr`, `ocr`, `copr`. Normal Codex and Copilot resume use their CLIs. OpenCode uses the shared local picker. | Decide whether all three should show fzf on bare resume. | |
| 6.03 | Exact ID | Linux `cr <UUID>` uses the Herdr helper. Git Bash calls Codex directly. OpenCode and Copilot accept explicit IDs through their wrappers. | Prefer exact IDs for recovery. Never infer an ID solely from a title. | |
| 6.04 | Latest here | `crl`, `ocrl`, `coprl` use the current directory. | Keep exact-folder matching or explicitly request repository-wide matching. | |
| 6.05 | Search | `crf`, `ocrf`, `coprf`. Generic picker searches displayed metadata. Linux Codex has a richer picker. | Decide whether to include full message text. That adds I/O and private data to caches. | |
| 6.06 | Resume folder | Codex `tui.resume_cwd=session`. The shared picker changes to the saved directory before launch. | Preserve the original folder and report a missing folder instead of guessing. | |
| 6.07 | Include archived | Linux Codex has archive-aware support. The generic Codex and OpenCode queries omit archived rows. | Make archive search an explicit action. | |
| 6.08 | Child sessions | Generic OpenCode picker lists top-level conversations. | Add a separate child view if needed. Keep normal search uncluttered. | |
| 6.09 | Titles | No common renaming policy. | Use a short stable task name plus project. Require unique names where used for recovery. | |
| 6.10 | Workspace tabs | OpenCode `tabs.mode=off`. The saved tab choices are dormant while off. | Keep terminal tabs in charge or enable internal tabs. | |
| 6.11 | Tab scope and layout | OpenCode `tabs.scope=global`, `layout=horizontal`, `indicators=numbers`. | Prefer global or project-specific grouping if tabs are enabled. | |
| 6.12 | Tab navigation | OpenCode Ctrl+Shift+Tab goes back. Leader then I goes forward in tab history. | Check Rex and Herdr first. The terminal may consume these keys. | |
| 6.13 | New session location | OpenCode `session.new_location=inherit`. | Inherit the current location or choose a project explicitly. | |
| 6.14 | Sidebar | No personal OpenCode sidebar override. | Use automatic width behavior or pin it. Test narrow panes. | |
| 6.15 | Recent chats | Codex and Copilot `/resume`. OpenCode leader then O opens its menu. | Keep both in-app switching and shell pickers. | |
| 6.16 | Herdr versus Rex | Herdr has its own navigation, login shell, directory following and restore logic. | Choose one workspace owner on each host to avoid two restore attempts. | |
| 6.17 | Fork and resume | No automatic fork preference. | Use a fork for alternative solutions and preserve the original thread ID. | |
| 6.18 | Cross-host moves | Pickers read local state. Folder names can be identical on different hosts. | Move a reviewed summary explicitly. Keep live locks, credentials and indexes local. | |
| 6.19 | Retention | No common automatic purge. | Decide retention for history, transcripts, attachments and search caches separately. | |
| 6.20 | Recovery | Restoring a terminal layout, reconnecting a service and resuming a conversation are independent. | Verify the chat ID and folder after each restart. Never resend the last prompt automatically. | |

## 7. Instructions and discovery

```text
<mods>/apps/desktop/mods/ai-customization/scripts/
  personal.json → profiles.common.instructions.{tools,browser,sessions}
                → profiles["host/kubuntu-desktop"].instructions.host
                → profiles["host/kubuntu-laptop"].instructions.host
                → profiles["host/wsl-personal"].instructions.host
  agent_profiles.py → resolve, instruction_text, inspect
  ai-customization → separate Codex AGENTS.md publisher, see 14
  workstation.py → private settings root and device mapping

User files written by the three-tool adapter
  ~/.codex/AGENTS.md
  ~/.config/opencode/AGENTS.md
  ~/.copilot/copilot-instructions.md

Other places to check when behavior differs, only where present and supported
  ~/.codex/AGENTS.override.md
  ~/.codex/AGENTS.local.md                  input for the older publisher
  <repo>/AGENTS.md, <repo>/<subdir>/AGENTS.md
  <repo>/AGENTS.override.md
  <repo>/.github/copilot-instructions.md
  <repo>/.github/instructions/*.instructions.md
  <repo>/.codex/config.toml
  <repo>/opencode.json, <repo>/opencode.jsonc, <repo>/.opencode/
```

The repository and ancestor files an application discovers depend on its own version, trust settings and launch directory. The profile resolver’s project preview and each client’s own project discovery are separate mechanisms.

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 7.01 | Identify environment | Shared tools section asks for computer and project identification. | Keep a short preflight for multi-host work. | |
| 7.02 | Prefer local tools | Prefer existing CLIs with structured output. | Add a fallback order when the preferred command is unavailable. | |
| 7.03 | Protect private state | Common instruction keeps credentials and private state out of source control. | Include redacted logs, fixtures and screenshots in that rule. | |
| 7.04 | Preserve work | Use local sessions and tools and preserve unrelated edits and active terminals. | State how to handle dirty repositories and competing edits. | |
| 7.05 | Browser ownership | Personal base covers chat identification, workspace notes, explicit joining and own-tab boundaries. | Keep it short. Put browser procedures in the skill. | |
| 7.06 | Machine-specific text | Separate desktop, laptop and personal WSL instructions. | Keep machine facts in host layers. Avoid duplicated global instructions. | |
| 7.07 | Project rules | Repository instructions are discovered separately. | Keep build, test, branch and publishing expectations with the repository. | |
| 7.08 | Commit and push | No universal commit or push policy in the shared profile. | Preserve each repository’s policy. Avoid a global permission to publish. | |
| 7.09 | Change verification | No shared mandatory validation sequence. | Request targeted tests, a diff review, and explicit unverified items. | |
| 7.10 | Research evidence | No shared provider choice. | Require primary sources, dates where relevant, citations and prompt disclosure of unavailable tools. | |
| 7.11 | Communication | No common response-length or progress policy. | Choose concise direct answers, decision summaries and when to ask questions. | |
| 7.12 | Durable notes | No shared write-everything instruction. | Store decisions and evidence in project notes. Avoid full transcript dumps. | |
| 7.13 | Personal memory | No managed cross-client memory store. | Opt in per project or host. Keep sensitive material out of shared guidance. | |
| 7.14 | Instruction scope | The adapter replaces only its marked region. The other publisher can write the entire Codex guide. | Give each destination one writer. Review text outside the managed block. | |
| 7.15 | Exceptions | Same section key can be replaced by a more specific layer. | Use a separate section name to add guidance. Reuse a key only for deliberate replacement. | |

## 8. Skills, plugins and MCP

Use `~/.agents/skills/<name>/SKILL.md` as the shared personal destination. A scanner finding a skill does not guarantee that every installed client loads it. Verify availability in a new session. Keep the supporting files with the skill.

```text
<mods>/apps/desktop/mods/ai-customization/scripts/
  agent_profiles.py             multi-client skill discovery and settings adapters
  ai-customization              personal publication of reviewed Codex assets
  marketplace.py                catalog and installation UI
  marketplace_updates.py        update decisions
  discovery.py                  local discovery

Skill scan roots below ~ and, when selected, below <project>
  .agents/skills/               canonical shared destination
  .codex/skills/                keep built-in .system content intact
  .copilot/skills/
  .config/opencode/skills/
  .opencode/skills/
  .github/skills/
  .claude/skills/               compatibility scan only

Native configuration, where present
  ~/.codex/config.toml          [mcp_servers.<name>], [plugins], [marketplaces], notify
  ~/.codex/plugins/             installed assets and caches
  ~/.codex/hooks.json           optional hooks
  ~/.config/opencode/opencode.json or opencode.jsonc → plugins, mcp, permissions
  ~/.config/opencode/plugins/   optional local extensions
  ~/.copilot/settings.json      disabledMcpServers, enabledPlugins, extraKnownMarketplaces, hooks
  ~/.copilot/mcp-config.json    mcpServers
  ~/.copilot/hooks/             referenced local scripts
  <repo>/.github/hooks/         repository hooks if supported
```

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 8.01 | Shared skills | One canonical user destination. Other roots are scanned. | Keep one maintained copy and use supported discovery or a reviewed adapter. | |
| 8.02 | Skill source | Personal publisher can deploy a private skill package. | Keep reusable public skills separate from private workflows and machine data. | |
| 8.03 | Duplicate names | The scanner groups matching directory names and compares supporting-file hashes. | Keep identical duplicates only where necessary. Resolve differing contents before replacing anything. | |
| 8.04 | Project skills | Project roots are optional in the scanner. | Keep repository-specific procedures in that repository. Check client precedence. | |
| 8.05 | Built-in skills | Client installations may add their own skills. | Preserve built-ins. Disable individually only when the application supports it. | |
| 8.06 | Skill updates | No blanket auto-install in the shared agent manifest. | Review sources, pinned revisions, executable contents and dependencies before importing. | |
| 8.07 | Marketplace access | Separate Codex publisher and native clients can manage marketplaces. | Choose trusted catalogs per tool and decide how to handle updates. | |
| 8.08 | Plugins | No universal plugin list. Client plugins may bundle skills and MCP servers. | Inventory duplicates before enabling a plugin. Keep provider sign-in official. | |
| 8.09 | Commands and prompts | No shared command pack. | Promote reusable procedures to skills. Keep client-only slash commands native. | |
| 8.10 | MCP servers | No named server in the shared base. Each native format is separate. | Choose each server, tools, transport and hosts. Record a reason for each exception. | |
| 8.11 | Tool selection | Built-ins, plugins and MCP can expose overlapping actions. | Select one preferred path for GitHub, web search, fetching, browsers and documentation individually. | |
| 8.12 | Tool naming | No common naming override. | Use descriptive names that reveal where a tool runs. Preserve the underlying server name where required. | |
| 8.13 | Timeouts | No personal blanket startup or execution timeout. | Distinguish slow startup from slow queries. Prefer bounded calls and actionable errors. | |
| 8.14 | On-demand activation | No shared preload policy. | Defer infrequent tools where supported. Measure startup and first-call delay. | |
| 8.15 | Tool calling | Copilot `programmaticToolCalling=true`. | Keep if it improves multi-step tasks. Review what is visible in tool history. | |
| 8.16 | Hooks | No shared hook command. Client and repository scripts may still run. | Decide separately for session start, pre-tool checks, notifications and session end. | |
| 8.17 | Browser tools | Shared guidance covers workspace boundaries. Browser tools still require local installation. | Keep browser access scoped to the intended tab and environment. | |
| 8.18 | Unavailable tools | No universal fallback implemented. | Ask for an early warning and a statement of missing coverage before relying on partial results. | |
| 8.19 | Inventory checks | `mods ai-custom skills`, `mcp`, `plugins` and `hooks` inspect files and selected fields. | Verify actual registration separately. A listed server may be disabled, pending or offline. | |

## 9. Subagents and orchestration

These are mostly policy choices. A profile instruction can express a preference. It cannot grant an unsupported tool or override a higher-priority restriction.

```text
<mods>/apps/desktop/mods/ai-customization/scripts/personal.json
  profiles.common.instructions     no blanket delegation rule
  profiles.common.copilot          programmaticToolCalling
~/.codex/config.toml               [agents] and supported feature switches, when configured
~/.codex/agents/                   optional native agent definitions
~/.config/opencode/agents/         optional OpenCode agent definitions
~/.config/opencode/opencode.json{,c}
~/.copilot/settings.json           optional sessionDirectoryTool and sessionManagementTools
~/.copilot/agents/                 optional custom agents
<repo>/.github/agents/             project Copilot agents
<repo>/.opencode/agents/           project OpenCode agents
```

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 9.01 | Delegation trigger | No shared default. | Explicit requests only, or allow independent tasks when the client and project permit. | |
| 9.02 | Specialist roles | No shared custom agent definitions. | Choose reviewer, researcher and implementer roles separately. | |
| 9.03 | Parallelism | No common concurrency cap. | Set a small per-host cap or keep the native scheduler. | |
| 9.04 | Nesting | No shared depth policy. | Allow one layer unless a deeper tree has a clear use. | |
| 9.05 | File ownership | Shared instructions preserve unrelated edits. | Assign disjoint files or separate worktrees. Name one integrator for shared files. | |
| 9.06 | Context sharing | No common handoff format. | Share the smallest useful goal, constraints and file list. Exclude private conversation history. | |
| 9.07 | Tool access | No portable child-agent permission mapping. | Check whether each client inherits permissions, network and plugins. | |
| 9.08 | Discover sessions | No shared Copilot `sessionDirectoryTool` choice. | Allow discovery only on intended machines. | |
| 9.09 | List sessions | Copilot session-management controls are outside the personal base. | Decide whether listing session metadata is needed. | |
| 9.10 | Create sessions | No shared create setting. | Permit only where the parent is expected to delegate. | |
| 9.11 | Message sessions | No shared message setting. | Separate access to a tool from permission to contact another chat. | |
| 9.12 | Close sessions | No shared close setting. | Require explicit ownership and avoid closing unrelated sessions. | |
| 9.13 | Background jobs | Each client controls its own jobs and prompts. | Choose how to surface completion, failure and requests for input. | |
| 9.14 | Final review | No shared completion contract. | Require the parent to inspect changes, run integration checks and report unfinished work. | |

## 10. Permissions and execution

**The supplied personal profile deliberately enables unattended, full-access use.** A launcher can request broad access even when the corresponding profile is absent. Conversely, an organization policy, OS setting or explicit tool denial can constrain the result. Verify the effective permissions in the client.

```text
<mods>/apps/desktop/mods/ai-customization/scripts/personal.json
  profiles.unattended.codex.approval_policy          → never
  profiles.unattended.codex.default_permissions      → :danger-full-access
  profiles.unattended.codex.sandbox_mode             → null (remove the old key)
  profiles.unattended.opencode.cli.session/permissions → autoaccept
  profiles.unattended.copilot.defaultPermissionMode  → allow-all
<dotfiles>/scripts/configure-codex → ~/.codex/config.toml (access, approvals, questions, fast key)
<dotfiles>/config/shell/agents.sh → oc --auto behavior and cop --allow-all behavior

~/.codex/config.toml → default_permissions, approval_policy, [projects], [features], [windows]
~/.codex/rules/ and <repo>/.codex/ → additional rules or project settings if supported
~/.config/opencode/cli.json → session.permissions
~/.config/opencode/opencode.json or opencode.jsonc → permissions
~/.copilot/settings.json → defaultPermissionMode
~/.copilot/config.json → client-maintained trustedFolders and other state
```

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 10.01 | Codex execution | `:danger-full-access` in the profile and setup helper. | Retain full access on intended machines. Decide separately for untrusted source. | |
| 10.02 | Codex approvals | `never` in both places. | Keep independent of the filesystem access choice. | |
| 10.03 | Legacy sandbox setting | The unattended profile deletes `sandbox_mode`. | Avoid contradictory old and new keys. Removing a profile alone does not restore a deleted value. | |
| 10.04 | OpenCode approvals | CLI session `autoaccept` and launcher `--auto`. | Keep consistent with explicit tool restrictions. Test plain `opencode` and `oc` separately. | |
| 10.05 | Copilot approvals | `allow-all` and launcher `--allow-all`. | Keep native and shell defaults aligned. Check the UI access indicator. | |
| 10.06 | Restricted invocation | A direct executable can still read a full-access default. | Decide whether to add a clearly named restricted mode with a verified effective policy. | |
| 10.07 | Project trust | Trust lists belong to the local user and client. | Keep separate from approval settings. Never copy another machine’s trusted-folder list wholesale. | |
| 10.08 | External directories | No shared directory exceptions. | Scope exceptions to paths actually needed for the task. | |
| 10.09 | Shell choice | Native shell and login behavior vary by host. | Decide interactive versus noninteractive configuration, PATH and environment inheritance separately. | |
| 10.10 | Network and explicit denies | Shared access does not select a web provider or remove explicit denies. | Keep network and tool restrictions in the correct layer. | |
| 10.11 | Destructive actions | No universal permission to discard user edits or alter shared infrastructure. | Name actions requiring a separate decision, such as publishing or destructive cleanup. | |
| 10.12 | Sandboxing on Windows | No personal forced Windows implementation. | Treat the native sandbox implementation and permission preset as different settings. | |
| 10.13 | Hooks and scripts | A preapproved tool can still run repository hooks. | Review new executables before enabling them globally. | |
| 10.14 | Audit and recovery | No portable undo guarantee for tool side effects. | Prefer backups, reversible edits and a report of commands requiring manual recovery. | |

## 11. Accounts and networking

```text
Local state to inspect by location only
  ~/.codex/auth.json                              when file credentials are used
  ~/.local/share/opencode/auth.json               when file credentials are used
  ~/.copilot/config.json                          account and client state
  ~/.config/gh/hosts.yml                          GitHub CLI host state where present
  OS keychain or desktop wallet                   may own the actual credentials

Preferences and routing
  ~/.codex/config.toml                            providers, web_search, mcp_servers
  ~/.config/opencode/opencode.json or opencode.jsonc
                                                 providers, websearch, permissions, mcp
  ~/.copilot/settings.json                        disabledMcpServers and client preferences
  ~/.copilot/mcp-config.json                      mcpServers
  ~/.ssh/config                                   aliases, includes and host policies
  ~/.gitconfig                                    includes, URL rewrites and credential helpers
  <dotfiles>/config/shell/{common.sh,bashrc,zshrc,git-bash.sh}
  <dotfiles>/scripts/wsl-browser
  <dotfiles>/config/browser-workspace/README.md

Personal Linux provisioning
  <dotfiles>/profiles/common-linux.yml → kubuntu-laptop.yml → kubuntu-desktop.yml
  <dotfiles>/profiles/common-linux.yml → wsl-personal.yml
  <dotfiles>/ansible/local.yml → ansible/tasks/codex-remote-control.yml
  <dotfiles>/config/systemd/system/codex-remote-control.service.j2
    → /etc/systemd/system/codex-remote-control.service
  <dotfiles>/bin/dotfiles → ~/.codex/app-server-daemon/settings.json (daemon state)
  <dotfiles>/config/applications/chatgpt-headless.desktop
    → ~/.local/share/applications/chatgpt.desktop
    → ~/.config/autostart/chatgpt.desktop
    → ~/.config/ksmserverrc [General] excludeApps (set separately by bin/dotfiles)
  <dotfiles>/config/power/dot-codex-reconnect (selected laptop only)
    → /usr/local/libexec/dotfiles/dot-codex-reconnect
    → /usr/lib/systemd/system-sleep/dot-codex-reconnect
    → /etc/NetworkManager/dispatcher.d/{,pre-down.d/}90-dot-codex-reconnect

Process inputs to check for presence only
  HTTP_PROXY  HTTPS_PROXY  NO_PROXY  http_proxy  https_proxy  no_proxy
  SSL_CERT_FILE  NODE_EXTRA_CA_CERTS  SSH_AUTH_SOCK  BROWSER  REX_BROWSER
```

Keep sign-in separate from model choice. Choose the account using the client’s supported sign-in flow. A GitHub CLI login does not prove that Copilot, OpenCode or Codex is authenticated. The shared profile does not install a bridge that turns one subscription into another.

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 11.01 | Codex sign-in | Native sign-in and local credential storage. | Keep the official flow. Do not reuse another app’s tokens. | |
| 11.02 | OpenCode sign-in | No personal sign-in forced. | Choose supported GitHub Copilot or OpenAI authentication per environment and account policy. | |
| 11.03 | Copilot CLI sign-in | Managed outside the shared preference file. | Check the active GitHub account and available entitlement independently. | |
| 11.04 | Account switching | Local account selectors, credential stores and Git remotes can differ. | Identify the active account before publishing. Keep account identifiers private. | |
| 11.05 | Credential persistence | Native files and OS keychains differ by platform. | Choose available secure storage and decide what should happen when locked. | |
| 11.06 | Proxy inheritance | No personal proxy credentials or startup test. | Configure locally. Compare shell, service and desktop launch environments individually. | |
| 11.07 | Loopback and certificates | No common exception list. | Check local callback access and approved certificate trust. Keep certificate verification enabled. | |
| 11.08 | Browser open behavior | Depends on the process environment and terminal server. | Decide whether to use local, host-routed or manual link opening per machine. | |
| 11.09 | Public search | No shared mandatory search vendor. | Choose native search, a named tool or disabled. Define whether a fallback is acceptable. | |
| 11.10 | Page fetching | Separate from search. | Decide on direct fetch, reviewed relay or neither. Avoid sending private URLs to public services. | |
| 11.11 | Repository research | No forced shared GitHub MCP server. | Prefer authenticated `gh` where it covers the task. Decide whether another integration adds value. | |
| 11.12 | Tool failures | No common retry policy. | Bound retries. Distinguish a proxy failure, sign-in error, provider limit and unavailable site. | |
| 11.13 | SSH continuity | Depends on user SSH settings and local services. | Choose verified host aliases and whether to forward an agent per destination. | |
| 11.14 | Diagnostics and telemetry | No shared reporting choice. | Decide whether to enable optional diagnostics per tool. Redact local paths, URLs and headers. | |
| 11.15 | Remote Control | Kubuntu laptop and desktop select a system unit running Codex as the personal user in headless mode. The desktop inherits the laptop feature. | Choose headless, desktop-owned or disabled for each device. Review the service and login items together. | |
| 11.16 | Desktop session restore | The headless setup hides ChatGPT launchers and adds KDE session exclusions. | Check both autostart and KDE exclusions before switching back to a desktop client. | |
| 11.17 | Reconnect after sleep | One selected laptop profile uses device-specific sleep and network hooks to refresh stale standalone Codex connections. | Limit this workaround to affected machines. Test suspend and network changes before extending it. | |

## 12. Rex and terminal behavior

Rex is a separate client and server. Its keybindings run before a foreground app receives a key. A second multiplexer inside Rex can intercept keys too. The personal JSON is the shared source for the seven actions below. The native INI belongs to the Windows client. A deployment adapter must import those values.

```text
<dotfiles>/config/rex/keybindings.json → %LOCALAPPDATA%\Superlogical\Rex\config.ini → [keybinds]
  goto_anything      = (unbound)
  tab_new            = (unbound)
  tab_close          = ctrl+shift+w
  pane_split:right   = (unbound)
  pane_close         = (unbound)
  window_new         = (unbound)
  terminal_paste     = ctrl+shift+v, ctrl+v, shift+insert

Other possible input layers
  <dotfiles>/config/herdr/config.toml → ~/.config/herdr/config.toml → [keys]
  <dotfiles>/config/tmux/tmux.conf   → ~/.config/tmux/tmux.conf
  <dotfiles>/config/shell/{bashrc,zshrc,git-bash.sh}
  <dotfiles>/ansible/tasks/keyd.yml → <dotfiles>/config/keyd/copilot-right-control.conf
    → /etc/keyd/copilot-right-control.conf (hardware key remapping on selected devices)
  ~/.inputrc, terminal emulator and desktop shortcuts when present

Rex application state and optional host integration
  %LOCALAPPDATA%\Superlogical\Rex\config.ini → shells.*, client, server, ssh, updates, win32
  %APPDATA%\rex\init.lua
  ~/.config/systemd/user/rex.service and rex.service.d/*.conf on managed Linux hosts
  $XDG_STATE_HOME/rex/ or ~/.local/state/rex/ when configured that way

Separate Mac host list, outside the Linux and Windows profile review
  <dotfiles>/profiles/mac-rex.yml → <dotfiles>/scripts/mac-rex.py
  <dotfiles>/config/rex/mac-hosts.json → saved hosts in the Mac Rex store
  <dotfiles>/docs/mac-rex.md
```

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 12.01 | Go to anything | `goto_anything` unbound. | Keep Ctrl+E available for line end. | |
| 12.02 | New tab | `tab_new` unbound. | Keep Ctrl+T available for the transcript. | |
| 12.03 | Close tab | `tab_close=Ctrl+Shift+W`. | Preserve Ctrl+W for word deletion. | |
| 12.04 | Right split | `pane_split:right` unbound. | Use the UI or choose a sequence that survives terminal translation. | |
| 12.05 | Close pane | `pane_close` unbound. | Avoid accidental pane closure during editing. | |
| 12.06 | New window | `window_new` unbound. | Keep native CLI shortcuts available. | |
| 12.07 | Paste | Ctrl+V, Ctrl+Shift+V and Shift+Insert all invoke Rex terminal paste. | Keep image paste available. Test text, clipboard image, remote upload and file paths separately. | |
| 12.08 | Herdr interception | The supplied Herdr `new_workspace` includes **Ctrl+E** and prefix then Shift+N. | Remove only Ctrl+E there if line end should work inside Herdr too. | |
| 12.09 | Other collisions | Herdr also binds tab navigation. A nested tmux or desktop may claim keys. | Test once directly and once inside each multiplexer. | |
| 12.10 | Startup | No universal startup task in the shared key map. | Choose sign-in, manual start or an existing user service per host. | |
| 12.11 | Initial shell | Shared Git Bash startup is deliberately small. | Keep aliases, `cdcyg` and expected paths. Avoid extra prompts, network probes or completion stacks. | |
| 12.12 | Host definitions | Native host storage and Lua can both supply hosts. | Pick one owner for each host. Keep private endpoints out of the public file. | |
| 12.13 | Workspace recovery | Rex can restore saved layouts. Foreground programs may need a separate resume step. | Require a known conversation ID and a verified prompt before relaunch. | |
| 12.14 | Full-access chats | Automatic restoration depends on the app and its trust checks. | Preserve permission preferences. Use explicit resume where native restoration is unavailable. | |
| 12.15 | Uploads | Remote image paste can depend on state-directory free space. | Inspect the actual target filesystem before changing upload settings. Preserve the reserve. | |
| 12.16 | Browser integration | Rex can set `BROWSER` for new terminals. | Decide the helper per host. Turning it off does not close existing forwards. | |
| 12.17 | Forward lifetime | Manually opened and helper-created forwards are distinct. | Review before closing. Document any essential callbacks or tunnels privately. | |
| 12.18 | Terminal rendering | Font, size, padding, transparency, scrollback and cursor are outside the seven actions. | Review native client options one at a time. Prioritize readable status lines. | |
| 12.19 | Layout and attention | Sidebar, tab groups, sounds and activity indicators are client choices. | Keep host and project legible. Avoid duplicate notifications. | |
| 12.20 | Copy and selection | Application selection and terminal selection can conflict. | Choose the primary copy gesture and test multi-line code blocks. | |
| 12.21 | Desktop versus server update | Desktop app, bundled CLI and remote servers have distinct running processes. | Compare versions independently. Reconnect after restarting only the intended component. | |
| 12.22 | Physical Copilot key | Selected Kubuntu profiles map the hardware chord to Right Ctrl through keyd. This affects applications outside Copilot CLI. | Keep the remote desktop host key usable when changing shortcuts. | |

## 13. Performance and maintenance

```text
<dotfiles>/bin/upgrade-ai
<dotfiles>/scripts/upgrade_ai/{README.md,core.py,probe.py}
<dotfiles>/scripts/wsl-cli-updater.py
<dotfiles>/scripts/audit-updated-processes.py
<dotfiles>/scripts/{install-codex,configure-codex}
<dotfiles>/config/systemd/user/dot-ai-customization.{timer,service}
<dotfiles>/config/systemd/user/dot-herdr-{server,recovery}.service
<dotfiles>/ansible/tasks/codexbar.yml → <dotfiles>/scripts/codexbar-release.py
  → ~/.local/lib/dotfiles/codexbar/
  → ~/.local/bin/{codexbar,codexbar-linux}
  → ~/.local/share/applications/com.steipete.CodexBar.desktop
  → ~/.config/autostart/com.steipete.CodexBar.desktop

Local operational state, where installed
  $XDG_STATE_HOME/upgrade-ai/                 default ~/.local/state/upgrade-ai/
  ~/.codex/packages/standalone/current/bin/codex
  ~/.codex/packages/app-server-daemon/current/bin/codex
  ~/.codex/app-server-daemon/daemon.pid
  ~/.codex/app-server-control/app-server-control.sock
  ~/.local/state/opencode/service.json        includes private connection state
  ~/.copilot/settings.json                    client update preferences
  %LOCALAPPDATA%\Superlogical\Rex\config.ini → [updates]
```

The portable command covers local inventory and supported installers. A private deployment can add remote hosts, restarts and recovery. Do not assume that every installation offers the same actions. Preference publication, binary updates and service activation have separate controls.

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 13.01 | Update cadence | `upgrade-ai` is manual. Other scheduled tasks and in-app checks are separate. | Keep one update owner per install. Choose manual or scheduled per host. | |
| 13.02 | Release channel | Package manager, vendor releases and a bundled desktop client may disagree. | Choose stable or preview per tool. Display the channel and executable owner. | |
| 13.03 | Cache | The manual release lookup caches results for 15 minutes. `status --refresh` bypasses the cache. | Keep the cache or request a shorter interval. | |
| 13.04 | PATH and duplicates | Inventory reports installed path and shadowing. | Resolve duplicate launchers before upgrading an unexpected copy. | |
| 13.05 | Codex activation | Standalone CLI, managed package and running server can differ. | Upgrade the CLI first. Verify all three after activation. | |
| 13.06 | OpenCode activation | The service has its own runtime and state record. | Verify the live server after updating the CLI. A stale state file alone proves little. | |
| 13.07 | Copilot activation | CLI processes, native updater and optional background services are distinct. | Reopen selected chats. Treat independent servers separately. | |
| 13.08 | Rex activation | Each running server has its own version. | Review the affected server and chats before a restart. | |
| 13.09 | Idle requirement | Site-dependent. A shell sitting at a prompt may still contain a draft. | Use two continuous minutes of inactivity per host for routine restarts, including queues and pending prompts. | |
| 13.10 | Immediate override | Available only with an appropriate deployment adapter. | Offer explicit confirmation, list affected work and save recovery metadata before interruption. | |
| 13.11 | Rollback | Availability depends on installer and package type. | Retain known-good versions and verify the active process after rollback. | |
| 13.12 | Existing terminals | They can keep old shell definitions, processes and in-memory preferences. | Reload the smallest affected layer. Avoid restarting every tab for a shell edit. | |
| 13.13 | Process audit | The post-update audit can detect some replaced binaries and libraries. | Report inaccessible processes, interpreted code and assets it cannot verify. | |
| 13.14 | Shell startup | Git Bash has a small interactive path. Linux can load a richer stack. | Keep startup offline. Measure latency before adding plugins. | |
| 13.15 | Tool startup | No global eager connection policy. | Check MCP startup separately from first usable prompt and first useful response. | |
| 13.16 | Storage | Caches, sessions, logs, backups and uploads have separate owners. | Show usage before cleanup. Avoid age-based deletion of active sessions. | |
| 13.17 | Maintenance visibility | Text, JSON and an interactive picker are available. | Preserve color-free output and short failure messages. Keep private logs local. | |
| 13.18 | Version drift | Keymaps and schemas change independently of saved settings. | Retest shortcuts, launchers and recovery in a disposable session after significant upgrades. | |
| 13.19 | Personal Rex installer | The personal Linux playbook installs a pinned stable build when the user executable is missing. | Decide who upgrades an existing installation and how to verify the running version. | |
| 13.20 | CodexBar | Both Kubuntu profiles select this separate desktop utility and CLI. Its installer maintains matching releases. | Decide whether to keep the login item and desktop component on each device. | |

## 14. Dotfiles and Mods

**Recommended ownership** is to put a reusable setting in one place, consume it everywhere it applies, and store only exceptions in narrower layers. This table describes what to edit first. It does not migrate existing files.

| Change | Edit first | Verify |
|---|---|---|
| Shared behavior for coding clients | Mods `scripts/personal.json` | Preview each personal host and check the native key. |
| A preference special to one machine | A distinct local base or host layer | Compare the resolved value with and without that override. |
| Shell commands, OS packages, shortcuts in Rex | Dotfiles source | Test the launcher, terminal or provisioning path. |
| Sensitive routing or account details | Local store or approved private delivery | Check presence, ownership and connectivity without printing values. |
| Repository conventions | Repository instruction files | Start the tool at both the repository root and the relevant subdirectory. |
| Custom skills | Reviewed skill source | Compare the complete skill folder and verify discovery. |
| Live app state | Native app | Verify the active chat, permissions and version. Leave runtime databases local. |

### Two preference paths to distinguish

```text
Multi-client editor and terminal menu
  mods ai-custom
  <mods>/apps/desktop/mods/ai-customization/scripts/agent_profiles.py
  <mods>/apps/desktop/mods/ai-customization/scripts/personal.json
  ~/.config/mods/agents.json or MODS_AI_PROFILES
  ~/.local/state/mods/agent-revisions/
  MODS_AI_TARGETS and MODS_AI_TRANSPORT        optional read-only host comparisons

Original personal Codex publisher
  mods ai open
  <mods>/apps/desktop/mods/ai-customization/scripts/{ai-customization,workstation.py}
  <dotfiles>/scripts/{ai-customization,ai-customization-window}
  MODS_CONFIG_HOME                              defaults to ~/repos/mods-config
  <MODS_CONFIG_HOME>/manifest.json              host-to-profile mapping
  <MODS_CONFIG_HOME>/ai/preferences.json        preferences, instruction and package selections
  <MODS_CONFIG_HOME>/ai/skills/                 reviewed skill packages where present
  ~/.local/share/desktop-mods/agent-profile/    Linux local-only fallback
  %LOCALAPPDATA%\desktop-mods\agent-profile\   Windows local-only fallback
  ~/.codex/AGENTS.local.md                      local additions for this publisher
  ~/.local/state/dotfiles/ai-customization/     publisher state under XDG_STATE_HOME
  ~/.local/share/desktop-mods/ai-customization.disabled
  <dotfiles>/config/systemd/user/dot-ai-customization.timer
  <dotfiles>/config/systemd/user/dot-ai-customization.service
```

The checkout name alone does not select the personal publisher’s root. If you use a differently named private checkout, verify `MODS_CONFIG_HOME`. The fallback applies when neither a manifest nor a Git checkout exists at the configured root. The supplied personal user timer can call `mods ai sync --automatic` after startup and again after two minutes of inactivity of its service. Its installation and enablement are separate decisions.

| ID | Area | Current behavior or source | Consider | Decision |
|---|---|---|---|---|
| 14.01 | Shared defaults | Bundled personal profile is opt-in. | Keep shared behavior here and use private exceptions sparingly. | |
| 14.02 | Platform ownership | Dotfiles installs tools and supplies shell, terminal and service integration. | Keep UI preference mapping in Mods. Keep the OS bootstrap recoverable on its own. | |
| 14.03 | Native adapters | Only a handful of shared settings map directly across tools. | Prefer a native preference for different semantics. Mark unsupported mappings honestly. | |
| 14.04 | Shared shortcuts | The shortcut guide and actual bindings occupy different fields. | Update both together and retest a representative action. | |
| 14.05 | Pins | A deployment can import a reviewed revision. | Pin the profile, resolver and portable scripts separately. Record the revision each host consumes. | |
| 14.06 | Publisher overlap | Codex setup helper, multi-client resolver and original publisher can touch the same preferences. | Make setup seed-only, choose a single ongoing owner and retain a rollback route. | |
| 14.07 | Instructions overlap | Marked region versus whole Codex guide. | Keep one writer for the shared guide. Define where local additions belong. | |
| 14.08 | Host profiles | Host keys depend on exact IDs. | Keep stable IDs across renames or explicitly migrate the mapping. | |
| 14.09 | Tool and project overrides | Native fields win after shared mapping. Project layer is preview-only. | Record each exception at the narrowest supported scope. | |
| 14.10 | List edits | Arrays replace by default. | Use explicit append or remove for small exceptions to a shared list. | |
| 14.11 | Drift | Editing a managed value in-app can create a difference. | Choose per key whether to adopt, restore the profile or stop managing it. | |
| 14.12 | Delivery | Local application and cross-host comparison are separate. | Preview first. Apply only approved answers. Check the correct host afterwards. | |
| 14.13 | Backup and rollback | Each publisher has its own revision store. | Match the rollback to the writer and preserve subsequent edits. | |
| 14.14 | User interface | `mods ai-custom` offers the terminal menu and comparison UI. | Keep shell access, keyboard navigation and a machine-readable status view. | |
| 14.15 | Future settings | No Markdown-to-profile importer is part of this review. | Keep this as a durable decision record. Implement selected IDs through normal reviewed changes. | |

### Review one category at a time

1. Pick one row and try the current behavior with an expendable draft or temporary repository.
2. Record the intended result in **Decision**. Add a tool or host qualifier only if it differs.
3. During implementation, locate every writer for that key, preview the resolved change and check the diff for unrelated edits. Leave unanswered rows alone.
4. Verify in a newly launched session. If an older process differs, identify which layer it loaded before deciding whether to reopen it.
5. Keep the personal and private answers separate. Never paste raw status output, auth data, directory listings or transcripts into this public document.

Source references include the [profile adapter](https://github.com/DovieW/mods/blob/f09d11bdc6ae6cf2b9b6fe5b8b51a179dfccfa2d/apps/desktop/mods/ai-customization/scripts/agent_profiles.py), [personal profile and shortcut guide](https://github.com/DovieW/mods/blob/f09d11bdc6ae6cf2b9b6fe5b8b51a179dfccfa2d/apps/desktop/mods/ai-customization/scripts/personal.json), [Codex keymap at the reviewed version](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/tui/src/keymap.rs), [shell helpers](../config/shell/agents.sh), [Rex keys](../config/rex/keybindings.json), [Codex configuration helper](../scripts/configure-codex), [manual maintenance guide](../scripts/upgrade_ai/README.md) and local `copilot help input`. Native help takes precedence when an installed release differs.

## Exact profile keys

This lookup records the personal bundle at Mods `f09d11b` alongside dotfiles `f7cee33`. Recheck the current manifest before editing. Values below use JSON notation. Each key is relative to the named profile and tool. Use these entries to find settings in the source files.

```text
<mods>/apps/desktop/mods/ai-customization/scripts/personal.json
  profiles.common.settings.theme = "github"
    → opencode cli.theme/name, copilot theme
  profiles.common.settings.show_reasoning = true
    → opencode cli.session/thinking = "show", copilot showReasoning = true
  profiles.common.instructions
    → tools, browser, sessions
  profiles["host/kubuntu-desktop"].instructions
  profiles["host/kubuntu-laptop"].instructions
  profiles["host/wsl-personal"].instructions
    → host-specific text in the same managed block
```

The shared theme and reasoning display keys have no Codex mapping. Section 5 lists the Codex status fields in their actual order. This index covers display controls and the keys for changing effort, leaving the underlying model, effort, usage and pricing choices outside the review.

<details>
<summary>Codex keys by profile</summary>

```text
profiles.common.codex
  tui/resume_cwd = "session"
  tui/keymap/global/toggle_fast_mode = "alt-shift-f"
  features/default_mode_request_user_input = false
  tui/collapse_turn_details = true
  tui/status_line → see section 5
  tui/status_line_use_colors = true

profiles.unattended.codex
  approval_policy = "never"
  default_permissions = ":danger-full-access"
  sandbox_mode = null

profiles.shortcuts.codex
  tui/keymap/composer/queue = "tab"
  tui/keymap/global/open_transcript = ["ctrl-t", "alt-t"]
  tui/keymap/chat/increase_reasoning_effort = ["shift-up", "alt-."]
  tui/keymap/chat/decrease_reasoning_effort = ["shift-down", "alt-,"]
  tui/keymap/chat/edit_queued_message = ["shift-left", "alt-up"]
```

</details>

<details>
<summary>OpenCode keys by profile</summary>

```text
profiles.common.opencode
  cli.session/scrollbar = true
  cli.session/verbosity = "low"
  cli.tabs/mode = "off"
  cli.session/grouping = "auto"
  cli.prompt/paste = "compact"
  cli.session/image_preview = true
  cli.prompt/image_preview = true
  cli.animations = true
  cli.session/submit_scroll = "keep"
  cli.session/new_location = "inherit"
  cli.tabs/scope = "global"
  cli.tabs/layout = "horizontal"
  cli.tabs/indicators = "numbers"
  cli.attention/notifications = true

profiles.unattended.opencode
  cli.session/permissions = "autoaccept"

profiles.shortcuts.opencode
  cli.keybinds/prompt.queue = "tab,<leader>return"
  cli.keybinds/prompt.editor = "ctrl+g,<leader>e"
  cli.keybinds/session.first = "alt+home"
  cli.keybinds/session.timeline = "ctrl+t,alt+t,<leader>g"
  cli.keybinds/prompt.stash = "ctrl+s"
  cli.keybinds/prompt.stash.pop = "alt+s"
  cli.keybinds/prompt.stash.list = "alt+l"
  cli.keybinds/input.undo = "f7,ctrl+-,super+z"
  cli.keybinds/input.redo = "shift+f7,ctrl+.,super+shift+z"
  cli.keybinds/session.verbosity.cycle = "alt+r,alt+o"
  cli.keybinds/variant.cycle = "shift+up,alt+."
  cli.keybinds/variant.list = "shift+down,<leader>v"
  cli.keybinds/session.find = "f3,<leader>f,super+f"
  cli.keybinds/session.queued_prompts = "shift+left,alt+up,<leader>q"
  cli.keybinds/session.tab.previous = "ctrl+shift+tab"
  cli.keybinds/messages.copy = "ctrl+o,<leader>y"
  cli.keybinds/open.menu = "<leader>o"
  cli.keybinds/session.tab.history.forward = "<leader>i"
  cli.keybinds/input.select.up = "ctrl+shift+up"
  cli.keybinds/input.select.down = "ctrl+shift+down"
  cli.keybinds/input.select.left = "super+shift+left"
  cli.keybinds/session.background = "<leader>j"
  cli.keybinds/command.palette.show = "<leader>p,ctrl+shift+p"
  cli.keybinds/input.move.left = "left,ctrl+b"
  cli.keybinds/input.move.right = "right,ctrl+f"
  cli.keybinds/input.move.up = "up,ctrl+p"
  cli.keybinds/input.move.down = "down,ctrl+n"
  cli.keybinds/input.line.home = "ctrl+a,home"
  cli.keybinds/input.line.end = "ctrl+e,end"
  cli.keybinds/session.last = "alt+end"
  cli.keybinds/input.word.backward = "alt+b,alt+left,ctrl+left"
  cli.keybinds/input.word.forward = "alt+f,alt+right,ctrl+right"
  cli.keybinds/input.delete.to.line.start = "ctrl+u"
  cli.keybinds/input.delete.to.line.end = "ctrl+k"
  cli.keybinds/input.delete.word.backward = "ctrl+w,ctrl+backspace,alt+backspace,ctrl+alt+h"
  cli.keybinds/input.delete.word.forward = "alt+d,alt+delete,ctrl+delete"
  cli.keybinds/input.backspace = "backspace,shift+backspace,ctrl+h"
  cli.keybinds/input.delete = "delete,shift+delete,ctrl+d"
```

</details>

<details>
<summary>Copilot CLI keys by profile</summary>

```text
profiles.common.copilot
  footer/showAgent = true
  footer/showBranch = true
  footer/showContextWindow = true
  footer/showModelEffort = true
  footer/showQuota = true
  compactPaste = true
  footer/showCodeChanges = true
  footer/showSandbox = true
  footer/showYolo = true
  renderMarkdown = true
  programmaticToolCalling = true
  footer/showDirectory = true
  defaultMode = "interactive"

profiles.unattended.copilot
  defaultPermissionMode = "allow-all"

profiles.shortcuts.copilot
  timelineExpansion = "groups"
```

</details>

The Rex bindings come directly from [the seven-action map](../config/rex/keybindings.json). Section 12 describes their effects. They are independent of the three CLI profiles. The Copilot entry under `shortcuts` sets a timeline preference. It does not remap a keyboard shortcut.
