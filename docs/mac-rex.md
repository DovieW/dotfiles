# Mac Rex connections

The mac-rex profile saves Desktop and IdeaPad from [the host list](../config/rex/mac-hosts.json).
Install Rex and make its CLI available on PATH or at `~/.local/bin/rex`.
Use a separate checkout of DovieW/dotfiles if the Mac already has personal dotfiles.

```sh
python3 bin/dotfiles apply --profile mac-rex
python3 bin/dotfiles doctor --profile mac-rex
rex hosts check Desktop IdeaPad --json
```

Apply adds missing entries and stops on a conflicting label. Other hosts are left alone.
Doctor checks saved entries with the local Rex server running. The last command tests connectivity.
Open Rex yourself, choose a machine and start or resume a chat there.

If a connection fails, check Tailscale and test SSH to the full destination in the host list
with `ssh -o BatchMode=yes user@hostname hostname`. Verify host fingerprints on the target.
Keep SSH keys, host trust and authorization local. A replacement Mac needs its own key and
authorization on both targets. Remove the old key from both machines when retiring a Mac.
