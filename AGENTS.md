# Repository agent instructions

## Publish and reconcile every completed change

1. Identify this computer, its checkout and the other managed computer. Check
   both for active work and fetch the actual upstream before starting. Preserve
   staged, unstaged, untracked and linked-worktree changes. Use a separate
   worktree when ownership overlaps.
2. Validate the change, review its diff and check for secrets. Select only
   completed files or hunks from this task. Sign the commit and push it before
   reporting completion, without waiting for a reminder. Honor an explicit
   request to leave a change unpublished. Respect protected branches and
   narrower instructions for required reviews.
3. After each completed change, reconcile the desktop and laptop with the
   published branch. Fetch on each and fast-forward clean, tracking checkouts
   only. Compare both HEADs with the live GitHub branch and verify clean status.
   Use verified full MagicDNS names for remote commands. Keep private addresses
   and credentials outside public configuration.
4. Never use bulk auto-commit, force-push, destructive reset, blind stash or
   automatic conflict resolution. If signing, review, publication, connectivity
   or another person's work blocks sync, report precisely what remains and
   retry at the next opportunity. A cached tracking branch is insufficient
   evidence of synchronization. Shared Codex instruction changes require both
   machines online before deploying to either and verification on both.

## Never leave one-off fixes

Make every lasting setup, repair and upgrade reproducible from this repository.
Change the managed source and apply it through the normal provisioning path.
Cover every affected profile, including future installs and rebuilds. Express
hardware differences in profile or device data. Verify both a fresh install
and a repeat apply. Remove temporary diagnostic overrides after validation.
If deployment is blocked, record what remains and keep the fix open.

## Personal software

Read the [Personal software manifesto](https://github.com/DovieW/lifeops/blob/main/PERSONAL-SOFTWARE.md) for the design principles. Keep it independent of the build. Use personal names for applications, descriptive names for mods and verbs for actions. Preserve machine identifiers and compatibility commands. Look for an existing mod, capability or platform service to extend first.

Before substantial feature work, record the user routine, existing implementations, relevant applications and libraries, available and discoverable skills, extra capabilities, measured tradeoffs, decision and revisit criteria. Compare accessibility, usability, maintenance, licensing, risk, packaging, performance and development cost. Review sources, pins and executable behavior before installing or invoking a third-party skill.

Keep ImageGen CLI and Transcribe CLI permanently independent. An optional integration must use the published interface and work gracefully when the tool is absent. Never move their source, configuration, releases or credentials into Mods.

Keep OS provisioning, driver and privileged service configuration here. Put user-facing enhancement behavior in Mods. Preserve standalone recovery without a private checkout. Use `dotfiles` in scripts and `/usr/bin/dot` for Graphviz. The short `dot` alias is for interactive shells. Inspect managed settings with `mods ai status` after migration. A personal skill belongs in the private configuration checkout and must be reviewed, validated and published there.

## Package updates must activate running code

A successful package transaction does not mean running programs use the new
code. On 2026-10-02, an update restarted tailscaled but left its tray on the old
binary; the tray and daemon versions differed and exit-node controls were
confusing. The version mismatch was confirmed; its causal role in the incorrect
exit-node action was not proven.

For every new or modified updater, review executable replacement, loaded shared
libraries, daemon/client version alignment, and persisted settings. Reuse the
post-update process audit and add targeted activation handling where appropriate.
Automatically refresh only processes with verified ownership and safe restart
behavior; preserve user settings and do not start inactive apps. Protect unsaved
work, clipboard state, active containers, and remote-access sessions. Report
remaining reopen/restart/reboot requirements explicitly. Test current, stale,
inactive, and unavailable-process cases. Check mode must never restart programs.
Do not claim every process is current when audit access is incomplete or when
interpreted code, plugins, bundled assets, or changed libraries evade detection.

## Desktop wallet and remote recovery

Do not create temporary SDDM autologin as a remote-recovery shortcut. A
passwordless session leaves KDE Wallet locked, which can stall Bitwarden,
Git signing, and GitHub CLI. Use an existing session or a normal interactive
password login. If Bitwarden spins or authentication hangs, first run
`scripts/desktop-wallet` on the affected computer. A locked wallet requires
the user to unlock `kdewallet` in KWalletManager; do not remove its password,
delete wallet data, or store an unlock password in scripts.

## AI Customization on the IdeaPad

After deploying changes to AI Customization, reopen its running window in the
IdeaPad's existing KDE session without stealing focus or sending mouse or
keyboard input. Verify that the new window loaded in the background. Preserve
unsaved edits. If a background reopen cannot be done safely, leave the window
running and report what is blocking it.

## Tailscale names in configuration

Always use the full Tailscale MagicDNS name (`<machine>.<tailnet>.ts.net`)
for connections that run without someone typing the hostname. This includes
saved app connections, scripts, services, and automation. Short names depend on
DNS search settings. A router can resolve the same short name to a LAN address,
which caused Herdr's laptop connection to fail while the laptop was online in
Tailscale. Short SSH aliases are fine for people to type. Set their `HostName`
to the full MagicDNS name and preserve existing host-key verification when
changing an alias.

## “Finalize this computer” protocol

When the user says **“finalize this computer”**, **“finish setting up this
computer”**, or equivalent while working in this repository, treat it as the
defined device-finalization workflow. Do not interpret it as a request to
blindly apply the entire `kubuntu-laptop` profile.

1. Read `docs/finalize-computer.md` completely.
2. Run `bin/dotfiles finalize prepare --profile <profile>` to refresh the local,
   privacy-bounded inventory and `~/.local/state/dotfiles/finalization-handoff.md`.
3. Inspect the handoff and inventory plus current live hardware using
   read-only commands. Distinguish automatically detectable policy from a real
   device-specific exception.
4. Create or update `devices/<device-id>.yml` using
   `devices/example-device.yml`. Never commit raw serial numbers, product UUIDs,
   credentials, tokens, private keys, vault data, or unredacted command output.
5. Prefer improving safe hardware detection in the shared implementation over
   adding a device exception. Keep a device override only for genuine firmware,
   peripheral, display, or intended-use differences.
6. Validate repository tests and the relevant targeted/check-mode behavior.
   Review every privileged or externally visible change before applying it.
7. Run `bin/dotfiles finalize apply --profile <profile>` only after the tracked
   manifest accurately describes the reviewed machine.
   For native Kubuntu, confirm the early remote-support phase completed:
   Tailscale must be joined and normal key-only OpenSSH must be active. Do not
   substitute Tailscale SSH or place reusable private/auth keys on DOTBOOT.
8. Run `bin/dotfiles doctor --profile <profile>`. Enrollment, authentication,
   reboot, attached-display, and other physical acceptance boundaries must be
   reported separately; do not disguise them as completed validation.
9. Commit and push the durable source changes with selective staging. Refresh a
   DOTBOOT USB only after freshly verifying its removable hardware identity and
   stable serial-based path. Never infer a destructive media target.

An absent device manifest means the computer is new/unfinalized. A finalized
manifest is the durable recognition record used by future installs and chats.
The generated handoff is local state and must not be committed.

If the user corrected the OS hostname after identity bootstrap, use
`bin/dotfiles device rename OLD NEW --profile PROFILE`; do not delete device state or
create replacement credentials manually.

If two physical computers accidentally share one local device ID, do not use
`device rename`, because that would move the other computer's Bitwarden item.
Use `bin/dotfiles device restore-local --profile PROFILE` only after confirming the
current hostname-specific public key is already configured and present in the
Bitwarden SSH agent.
