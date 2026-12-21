# Manual upgrades

A developer should be able to spot an old live service even when a package
manager says everything is current. Check at the terminal, select changes,
then verify the executable and activate independently. No scheduling.

Use Python's standard library and the existing release installer, with fzf
when available and numbered choices otherwise. This avoids a UI dependency
on every host and keeps plain text, JSON and color-free output usable.
GitHub release queries use gh. The existing updater supplies verified asset
handling. Local Linux is the default. A deployment wrapper can supply its own
hosts, transports and restart checks without putting private topology here.
Revisit a full-screen UI only if the table and filtered picker become hard
to navigate. No external skills or plugins are needed.

## Using the command

Run `bin/upgrade-ai` in a terminal for the picker. Press Tab to mark several
entries, Enter to review and Esc to go back. Installation requires a typed
confirmation. Plain `status` never installs or activates anything. Use
`--refresh` to bypass the 15 minute release cache.

- `upgrade-ai status --all` includes optional developer tools.
- `upgrade-ai status codex --json` reports paths, owners and runtime versions.
- `upgrade-ai notes opencode` shows recent stable changes. The history query
  covers the latest 50 GitHub releases and truncates long descriptions.
- `upgrade-ai update` selects packages. The Linux implementation targets
  x86-64, Python 3.12+, curl, gh and the existing native or managed installers.
- `upgrade-ai sessions` lists detected processes on Linux. Reopen stale chats
  manually unless your site supplies a session manager.
- `upgrade-ai history` lists the latest 50 actions. `rollback` restores
  a local native executable after digest and version checks. It leaves
  helpers and running processes alone. Use the original package manager
  for managed packages.

State lives under `$XDG_STATE_HOME/upgrade-ai` (default
`~/.local/state/upgrade-ai`). Keep it private. Browsing and confirmation
prompts leave the updater lock free. Installs and rollbacks take the legacy
updater lock and recheck their targets. Site adapters can reserve one host
during a restart. Other hosts can restart independently. Close pickers
started before this change if they still hold the old lock.

Native assets require upstream SHA-256 digests. After local
changes the process audit reports stale executables, replaced libraries,
inaccessible processes and the reboot marker. The native Linux implementation
leaves service activation to the user. An inactive service stays inactive.

Run `python3 -B -m unittest discover -s tests -p test_upgrade_ai.py` to test
without installing packages or opening a terminal session.
