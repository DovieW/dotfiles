# Mac sticker studio

Run the installed Sticker Studio.command from Finder when ready. Select **Stickers** in Rex. From an existing Rex shell, use `~/.local/bin/sticker-studio --codex`. Read the shared CURRENT.md before continuing. The NAS files carry the handoff between Codex and Skydive. Review the active document and last save before switching control.

## Restore

1. Install the signed [Rex Mac app](https://www.superlogical.com/rex/download) in Applications. The 1.0.1 release includes its CLI at `/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex`. Link this into ~/.local/bin as rex if missing. Check `rex version`. Install Codex separately and confirm `codex login status`.
2. Use Finder to mount the sticker folder at /Volumes/Stickers. Store its full SMB URL with the NAS MagicDNS name and URL-encoded folder path in ~/.local/share/sticker-studio/share-url. Keep credentials in Keychain. The launcher requests a mount only when started locally and the folder is absent.
3. Keep this checkout separate from the Mac owner's existing dotfiles. Run with Homebrew Python from the DovieW checkout or the exported profile folder. Apply prepares an isolated virtual environment, installs the launcher, and verifies access to the mounted project. It never opens Finder. The doctor and check modes only verify the setup.

```sh
/opt/homebrew/bin/python3 bin/dotfiles apply --profile mac-studio
/opt/homebrew/bin/python3 bin/dotfiles doctor --profile mac-studio
```

The launcher lives under ~/.local/share/sticker-studio with links at ~/Applications/Sticker Studio.command and ~/.local/bin/sticker-studio. The mount URL remains local. Use Templates/Letter-layout.md on the share for a calibration example. The generator creates files only. Ask before printing or cutting.

To undo, verify the shortcut targets and unlink those two shortcuts. Remove the managed launcher and its venv only after closing studio sessions. Keep the share URL for a reinstall. Leave existing Rex and Codex installations and NAS data intact.
