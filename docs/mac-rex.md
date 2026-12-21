# Rex on macOS

Run from a separate DovieW/dotfiles checkout with Python 3 on macOS 15 or later.
Apply installs Rex 1.0.1 (build 2429) from the [stable feed](https://blob.superlogical.com/public/rex-app/stable/appcast.xml)
when absent. It verifies the pinned SHA-256 and app signature, uses /Applications when
writable or ~/Applications otherwise, and links the bundled CLI at `~/.local/bin/rex`.
Existing installations stay in place. Use Rex for upgrades. The profile can start the
background server to save [both hosts](../config/rex/mac-hosts.json). Open the GUI manually.

```sh
python3 bin/dotfiles apply --profile mac-rex
python3 bin/dotfiles doctor --profile mac-rex
~/.local/bin/rex hosts check Desktop IdeaPad --json
```

Apply adds missing entries and stops on a conflicting label. Other hosts are left alone.
Doctor checks saved entries with the local Rex server running. The last command tests connectivity.
Open Rex yourself, choose a machine and start or resume a chat there.

If a connection fails, check Tailscale and test SSH to the full destination in the host list
with `ssh -o BatchMode=yes user@hostname hostname`. Verify host fingerprints on the target.
Keep SSH keys, host trust and authorization local. A replacement Mac needs its own key and
authorization on both targets. Remove the old key from both machines when retiring a Mac.
