# Craft apps on Kubuntu

Both personal Kubuntu profiles include the [18 ArtCraft apps](https://getartcraft.com/apps),
[ArtCraft Launcher](https://github.com/storytold/craft-launcher) and
[SolidCraft](https://github.com/tangency-labs/solidcraft). Search the KDE menu
for an editor, or run its CLI directly, for example `photocraft-cli --help`.
Use CADCraft for drafting and SolidCraft for parametric models.

The existing external Debian installer handles these native x86_64 packages.
It selects non-draft, non-prerelease GitHub assets and checks their SHA-256
digests. The stable release channel includes early software. Versions can
change between installs. Use the regular `app-updates` tag to refresh all
managed applications. Reopen an updated editor after saving your work.
The launcher is available on demand. Avoid updating the same app concurrently.

Some packages add a system APT source during installation. The playbook
prepares a disabled source before installation and preserves any existing
file at that path. The packages register file types with KDE. This profile
does not choose default handlers or configure agent access. See
[FilmCraft](filmcraft.md) for its separate, optional bridge.

Use copies of originals and check exported dimensions and content before
printing or cutting. [Craft Anything](https://github.com/storytold/craft-anything)
can invoke agents with their existing permissions. Use an isolated workspace
or VM for unfamiliar code. Installing the CLI does not require connecting it.

To retire an app, remove it from the inherited profile and review the removal
plan with `apt-get -s remove PACKAGE` before uninstalling. Preserve projects
and settings independently of the package cache.
