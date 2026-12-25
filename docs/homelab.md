# Homelab integration

Workstations and infrastructure have deliberately separate sources of truth:

- Public `DovieW/dotfiles` owns local clients, the `dotfiles homelab` adapter,
  optional checkout installation and the FZF interface.
- Private `DovieW/homelab` owns the standalone CLI, credential retrieval,
  reviewed TrueNAS inventory and authoritative tailnet policy.
- Application repositories continue to own their compose files, secrets, and
  lifecycle tooling.

## Install and use

Run `dotfiles homelab sync` to fetch the trusted checkout and install
`homelab` on Linux. Keep existing checkout directories and aliases intact.
Use `homelab registration` for a preview of the bootstrap reference update,
then `homelab registration --apply` to save it in Bitwarden.
Use `homelab hosts --json` for offline lookup. The interactive shortcut
`dot homelab hosts --json` invokes the same private command.

## Day-to-day commands

Run `dotfiles homelab` for the complete described FZF menu, or call actions directly:

```bash
dotfiles homelab status
dotfiles homelab doctor
dotfiles homelab alerts
dotfiles homelab diff truenas
dotfiles homelab diff tailscale
dotfiles homelab apps
dotfiles homelab backups
```

These operations are read-only. Remote changes require an explicit target:

```bash
dotfiles homelab apply truenas
dotfiles homelab apply tailscale
dotfiles homelab rollback truenas RUN_ID
dotfiles homelab rollback tailscale RUN_ID
```

An apply prints the exact diff, creates an owner-only pre-change backup under
`~/.local/state/homelab-infra/backups`, and requires the operator to type a
target-specific confirmation. The first release can only start or stop managed
services/applications and publish a validated tailnet policy. Storage, shares,
snapshots, upgrades, and deletion remain audit-only.

Rollback is restricted to that same narrow mutation set. It previews the
restoration, creates a fresh pre-rollback backup, and requires the exact typed
confirmation `rollback TARGET`. There is no unattended confirmation bypass.

## Credentials

Use a scoped Tailscale OAuth client, not an expiring user API token:

```bash
dotfiles secrets tailscale-oauth
```

The command validates policy read access, stores the client ID and secret in
`dotfiles/tailscale-oauth`, and moves the superseded `dotfiles/tailscale-api`
item to Bitwarden trash. One-hour access tokens are minted in memory.

Create separate TrueNAS 25.10 JSON-RPC identities and store them independently:

```bash
dotfiles secrets truenas-api --role audit
dotfiles secrets truenas-api --role operator
```

TrueNAS ships with a self-signed `localhost` certificate. Credential setup
shows its SHA-256 fingerprint and asks for a one-time `trust` confirmation.
The exact certificate is then pinned in Bitwarden. Routine commands remain
encrypted and automatic, while an unexpected certificate change is rejected
before an API key is sent. No private CA setup or global insecure TLS setting
is required.

The audit identity handles status, doctor, diff, and inventory. The operator
identity should have only the service/application runtime permissions needed by
the supported apply path. SSH is retained for bootstrap and break-glass work,
not routine management.

No secret is loaded by shell startup, printed, placed in command arguments, or
written to either Git repository.

## Why forward to a separate command

The daily routine is to inspect infrastructure from either computer and still
be able to repair a workstation with only this public repository. The previous
adapter enumerated 12 actions and duplicated credential selection and TLS
setup. A second parser would require two releases for every new command.
The existing Python standard library, Git and SSH support pass-through, and
the installed private CLI owns live credentials and confirmations. This uses
the existing terminal, FZF and screen-reader friendly text output without a
new package, third-party skill, browser or license. Direct lookup has no
network cost. Commands that examine remote state still depend on those APIs.

The tradeoff is that the private CLI must be installed to run private checks.
Public validation and recovery remain independent. Refuse to substitute an
unrelated origin or executable. Revisit packaging if more operating systems
need a native entry point or updates begin to require coordinated releases.
