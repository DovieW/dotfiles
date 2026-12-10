---
name: wsl-ssh-tunnel
description: Use an existing SSH alias to run WSL-side commands from an approved SSH host. Use for WSL browser sessions and distinguishing the reverse tunnel from a development server forward.
---

# Using the WSL SSH tunnel

This skill assumes the user has already set up an approved, loopback-only
reverse tunnel and pinned the WSL SSH host key. It does not configure SSH keys,
listeners, or services. For setup, repair, and chat-history tools, use the
machine owner's private runbook.

From the SSH host, check the installed `wsl` alias before running a command:

```bash
ssh -x -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no wsl true
```

If it fails, do not relax host-key checks or switch to another host. Verify that
WSL is running and ask the tunnel owner to check their setup. Do not use the
tunnel to post to, rename, or modify another agent's chat or workspace.

## WSL Chrome

Follow the [WSL Chrome skill](../wsl-chrome-browser/SKILL.md). Run `dot wsl-browser`
inside WSL, not on the SSH host. Pass a WSL project path to `find --path` if the
remote shell starts outside that project. This uses the same browser registry
as agents running locally in WSL. No SSH X11 forwarding or Chrome debugging
port is needed. A visible WSLg window appears on the user's Windows desktop.

The reverse SSH tunnel only runs the commands in WSL. If `open --from dovw`
is needed for a dev server on the SSH host, the CLI opens a separate approved
connection from WSL using its configured `dovw` alias. Verify both hops
independently. Do not repurpose the reverse tunnel's restricted key or expand
its permissions. The development forward binds only to WSL loopback.

Use the same environment and chat ID after reconnecting. Stop your browser
session and its forwards when the task ends unless the user asks to keep them.
