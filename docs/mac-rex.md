# Rex on macOS

Run from a separate DovieW/dotfiles checkout with Python 3 on macOS 15 or later.
Apply installs Rex 1.0.1 (build 2429) from the [stable feed](https://blob.superlogical.com/public/rex-app/stable/appcast.xml)
when absent. It verifies the pinned SHA-256 and app signature, uses /Applications when
writable or ~/Applications otherwise, and links the bundled CLI at `~/.local/bin/rex`.
Existing installations stay in place. Use Rex for upgrades. The profile can start the
background server to save [both logical hosts](../config/rex/mac-hosts.json).
First configure the [private destinations](maintenance.md#private-destinations)
for `desktop` and `laptop`. Open the GUI manually.

```sh
python3 bin/dotfiles apply --profile mac-rex
python3 bin/dotfiles doctor --profile mac-rex
~/.local/bin/rex hosts check Desktop IdeaPad --json
```

Apply adds hosts to both the CLI and the Rex.app version 1 directory (RexSync.servers).
It preserves other entries and stops on conflicts. Close the GUI before adding missing
app hosts so it cannot overwrite the changes. Repeat runs leave configured hosts alone.
Doctor checks both directories with the local Rex server running. The last command tests connectivity.
In Rex use New Session on Host… (Option-Command-N) to choose a machine.

If a connection fails, check Tailscale and test SSH to the full destination in the host list
with `ssh -o BatchMode=yes user@hostname hostname`. Verify host fingerprints on the target.
Keep SSH keys, host trust and authorization local. A replacement Mac needs its own key and
authorization on both targets. Remove the old key from both machines when retiring a Mac.
