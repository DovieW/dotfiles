#!/usr/bin/env python3
"""Update the supported Linux CLI tools locally and on the shared VM mount."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shlex
import shutil
import subprocess
import tarfile
import tempfile


TOOLS = {
    "bat": ("sharkdp/bat", "bat-v{v}-x86_64-unknown-linux-musl.tar.gz", "bat"),
    "btop": ("aristocratos/btop", "btop-x86_64-unknown-linux-musl.tar.gz", "btop"),
    "claude": ("anthropics/claude-code", "claude-linux-x64.tar.gz", "claude"),
    "codex": ("openai/codex", "codex-x86_64-unknown-linux-musl.tar.gz", "codex-x86_64-unknown-linux-musl"),
    "copilot": ("github/copilot-cli", "copilot-linux-x64.tar.gz", "copilot"),
    "delta": ("dandavison/delta", "delta-{v}-x86_64-unknown-linux-gnu.tar.gz", "delta"),
    "duf": ("muesli/duf", "duf_{v}_linux_x86_64.tar.gz", "duf"),
    "dust": ("bootandy/dust", "dust-v{v}-x86_64-unknown-linux-gnu.tar.gz", "dust"),
    "eza": ("eza-community/eza", "eza_x86_64-unknown-linux-gnu.tar.gz", "eza"),
    "fd": ("sharkdp/fd", "fd-v{v}-x86_64-unknown-linux-gnu.tar.gz", "fd"),
    "fzf": ("junegunn/fzf", "fzf-{v}-linux_amd64.tar.gz", "fzf"),
    "gh": ("cli/cli", "gh_{v}_linux_amd64.tar.gz", "gh"),
    "herdr": ("herdrdev/herdr", "herdr-linux-x86_64", None),
    "jira": ("ankitpokhrel/jira-cli", "jira_{v}_linux_x86_64.tar.gz", "jira"),
    "lazydocker": ("jesseduffield/lazydocker", "lazydocker_{v}_Linux_x86_64.tar.gz", "lazydocker"),
    "lazygit": ("jesseduffield/lazygit", "lazygit_{v}_linux_x86_64.tar.gz", "lazygit"),
    "opencode": ("anomalyco/opencode", "opencode-linux-x64.tar.gz", "opencode"),
    "pi": ("earendil-works/pi", "pi-linux-x64.tar.gz", "pi"),
    "rg": ("BurntSushi/ripgrep", "ripgrep-{v}-x86_64-unknown-linux-musl.tar.gz", "rg"),
    "shellcheck": ("koalaman/shellcheck", "shellcheck-v{v}.linux.x86_64.tar.xz", "shellcheck"),
    "zoxide": ("ajeetdsouza/zoxide", "zoxide-{v}-x86_64-unknown-linux-musl.tar.gz", "zoxide"),
}
DAILY_TOOLS = ("copilot", "gh", "codex", "claude", "opencode", "pi")


def scheduled_tools(group, *, remote=False):
    if remote:
        return () if group == "daily" else tuple(TOOLS)
    return DAILY_TOOLS if group == "daily" else tuple(name for name in TOOLS if name not in DAILY_TOOLS)


DEST = os.environ.get("DOT_CLI_DEST", "")
BACKUP = os.environ.get("DOT_CLI_BACKUP", "")
MOUNT = os.environ.get("DOT_CLI_MOUNT", "")
SSH_OPTIONS = ["-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oForwardAgent=no",
               "-oConnectTimeout=8", "-oServerAliveInterval=10", "-oServerAliveCountMax=2"]
VERSION = re.compile(r"(?<![\d.])(\d+)\.(\d+)\.(\d+)(?!\d|\.\d)(-[A-Za-z][\w.-]*)?")
BREW = Path("/home/linuxbrew/.linuxbrew/bin/brew")
HOME = Path.home()
LOCAL = HOME / ".local/bin"

REMOTE_PUBLISH = r"""
set -eu
dest=$1 backup=$2 stage=$3 name=$4 mode=$5 expected=$6 staged_digest=$7
[ "$(findmnt -T "$dest" -no TARGET)" = "$expected_mount" ]
[ "$(findmnt -T "$backup" -no TARGET)" = "$expected_mount" ]
lock="$backup/.dot-wsl-cli-update.lock"
if [ ! -e "$lock" ]; then
    (umask 077; set -C; : >"$lock") || [ -f "$lock" ] || exit 7
fi
[ -f "$lock" ] && [ ! -L "$lock" ] || exit 7
# Inherited NFS ACLs may allow creation but deny subsequent writes until chmod.
if [ ! -w "$lock" ] && [ "$(stat -c %u "$lock")" = "$(id -u)" ]; then
    chmod 600 "$lock" || exit 7
fi
[ -w "$lock" ] || exit 7
exec 9<>"$lock"
flock -w 20 9 || exit 7
live="$dest/$name"
if [ "$mode" = missing ]; then
    [ ! -e "$live" ] && [ ! -L "$live" ] || exit 3
else
    [ -f "$live" ] && [ ! -L "$live" ] || exit 3
    current=$(sha256sum -- "$live")
    [ "${current%% *}" = "$expected" ] || exit 3
fi
staged_sum=$(sha256sum -- "$stage/$name")
[ "${staged_sum%% *}" = "$staged_digest" ] || exit 4
if [ "$name" != pi ]; then
    chmod 755 "$stage/$name"
    if [ "$name" = jira ]; then set -- version; else set -- --version; fi
    timeout 20 "$stage/$name" "$@" >/dev/null || exit 5
fi
incoming=$(mktemp "$dest/.dot-cli-$name.XXXXXXXX")
package=''
unpacked=''
cleanup() {
    rm -f -- "$incoming"
    if [ -n "$package" ]; then rm -rf -- "$package"; fi
    if [ -n "$unpacked" ]; then rm -rf -- "$unpacked"; fi
}
trap cleanup EXIT
chmod u+w "$incoming"
if [ "$name" = pi ]; then
    unpacked=$(mktemp -d "$stage/pi.XXXXXXXX")
    tar --extract --gzip --no-same-owner --strip-components=1 \
        --file "$stage/$name" --directory "$unpacked"
    package=$(mktemp -d "$dest/.dot-cli-pi.XXXXXXXX")
    chmod 755 "$package"
    # The mount can create directories without owner write access until chmod.
    find "$unpacked" -mindepth 1 -type d -exec sh -c '
        set -eu
        source=$1 target=$2; shift 2
        for item do install -d -m 755 -- "$target/${item#"$source"/}"; done
    ' sh "$unpacked" "$package" {} +
    find "$unpacked" -type f -exec sh -c '
        set -eu
        source=$1 target=$2; shift 2
        for item do
            mode=644; if [ -x "$item" ]; then mode=755; fi
            install -m "$mode" -- "$item" "$target/${item#"$source"/}"
        done
    ' sh "$unpacked" "$package" {} +
    diff -qr -- "$unpacked" "$package" || exit 4
    printf '#!/bin/sh\nexec "%s/pi" "$@"\n' "$package" >"$incoming"
else
    cp -- "$stage/$name" "$incoming"
    incoming_sum=$(sha256sum -- "$incoming")
    [ "${incoming_sum%% *}" = "$staged_digest" ] || exit 4
fi
chmod 755 "$incoming"
if [ "$name" = pi ]; then timeout 20 "$incoming" --version >/dev/null || exit 5; fi
if [ "$mode" = present ]; then
    old=$(mktemp "$backup/$name.dot-update.XXXXXXXX")
    if ! cp -p -- "$live" "$old"; then
        rm -f -- "$old"
        exit 6
    fi
fi
mv -T -- "$incoming" "$live"
package=''
rm -f -- "$stage/$name"
"""

REMOTE_INVENTORY = r"""
set -eu
dest=$1 backup=$2
shift 2
[ "$(uname -m)" = x86_64 ]
[ "$(findmnt -T "$dest" -no TARGET)" = "$expected_mount" ]
[ "$(findmnt -T "$backup" -no TARGET)" = "$expected_mount" ]
[ -w "$dest" ] && [ -w "$backup" ]
command -v flock >/dev/null
for name do
    live="$dest/$name"
    if [ -L "$live" ] || { [ -e "$live" ] && [ ! -f "$live" ]; }; then
        printf 'DOT_BIN\t%s\tunsupported\t-\t-\n' "$name"
    elif [ -f "$live" ]; then
        sum=$(sha256sum -- "$live")
        if [ "$name" = jira ]; then arg=version; else arg=--version; fi
        if text=$(timeout 12 "$live" "$arg" 2>&1); then
            text=$(printf '%s' "$text" | tr '\r\n\t' '   ')
        else
            text=-
        fi
        printf 'DOT_BIN\t%s\tpresent\t%s\t%s\n' "$name" "${sum%% *}" "$text"
    else
        printf 'DOT_BIN\t%s\tmissing\t-\t-\n' "$name"
    fi
done
"""


def version(text):
    match = VERSION.search(text)
    return (*map(int, match.groups()[:3]), int(match[4] is None)) if match else None


def capture(args, timeout=30, **kwargs):
    return subprocess.run(args, text=True, capture_output=True, check=True,
                          timeout=timeout, **kwargs).stdout


def probe(path, name):
    return version(capture([path, "version" if name == "jira" else "--version"]))


CURL = ["curl", "--fail", "--silent", "--show-error", "--location",
        "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "10",
        "--user-agent", "dotfiles-wsl-cli-updater"]


def release(name):
    repo, pattern, _ = TOOLS[name]
    args = [*CURL, "--max-time", "25", "--max-redirs", "0"]
    header = None
    if os.environ.get("DOT_WSL_CLI_GITHUB_AUTH") == "1":
        token = capture(["gh", "auth", "token", "--hostname", "github.com"]).strip()
        if not re.fullmatch(r"[A-Za-z0-9_]+", token):
            raise ValueError("could not load a GitHub token from the local gh sign-in")
        args += ["--header", "@-"]
        header = f"Authorization: Bearer {token}\n"
    info = json.loads(capture([*args, f"https://api.github.com/repos/{repo}/releases/latest"],
                              input=header))
    tag = info["tag_name"].removeprefix("rust-" if name == "codex" else "").removeprefix("v")
    match = VERSION.fullmatch(tag)
    if info["prerelease"] or info["draft"] or not match or match[4]:
        raise ValueError(f"unexpected stable release tag {tag!r}")
    expected = pattern.format(v=tag)
    assets = [asset for asset in info["assets"] if asset["name"] == expected]
    if len(assets) != 1:
        raise ValueError(f"stable release has no unique {expected} asset")
    return tag, assets[0]


def fetch(name, tag, asset, directory):
    archive = directory / "asset"
    output = directory / name
    url = asset["browser_download_url"]
    repo = TOOLS[name][0]
    if not url.startswith(f"https://github.com/{repo}/releases/download/"):
        raise ValueError("unexpected release asset URL")
    subprocess.run([*CURL, "--max-time", "180", "--output", archive, url],
                   check=True, timeout=190)
    digest = asset.get("digest")
    if digest:
        with archive.open("rb") as stream:
            if digest != "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest():
                raise ValueError("release asset checksum mismatch")
    elif name == "pi":
        raise ValueError("the Pi bundle requires an upstream asset checksum")
    else:
        print(f"{name}: upstream asset has no API digest", flush=True)
    member = TOOLS[name][2]
    if name == "pi":
        extract_pi(archive, directory)
        output = directory / "pi/pi"
    elif member is None:
        archive.rename(output)
    else:
        with tarfile.open(archive, "r:*") as package:
            matches = [item for item in package if item.isfile()
                       and PurePosixPath(item.name).name == member]
            if len(matches) != 1:
                raise ValueError("archive does not contain one regular executable")
            with package.extractfile(matches[0]) as source, output.open("wb") as target:
                shutil.copyfileobj(source, target)
    with output.open("rb") as stream:
        if stream.read(4) != b"\x7fELF":
            raise ValueError("expected a native ELF executable")
    output.chmod(0o755)
    if probe(output, name) != version(tag):
        raise ValueError("downloaded executable version does not match the stable release")
    return archive if name == "pi" else output


def extract_pi(archive, directory):
    with tarfile.open(archive, "r:gz") as package:
        names = set()
        for item in package.getmembers():
            path = PurePosixPath(item.name)
            if (not path.parts or path.parts[0] != "pi" or ".." in path.parts
                    or path in names or not (item.isfile() or item.isdir())):
                raise ValueError("invalid Pi bundle entry")
            names.add(path)
        package.extractall(directory, filter="data")


def npm_node():
    candidates = sorted((HOME / ".nvm/versions/node").glob("*/bin/node"),
                        key=lambda node: version(node.parent.parent.name) or (0,), reverse=True)
    for node in candidates:
        wrapper = node.with_name("copilot")
        npm = node.with_name("npm")
        if npm.exists() and wrapper.is_symlink() and "/@github/copilot/" in str(wrapper.resolve()):
            return node, npm, wrapper
    return None


def local_install(name):
    if (name == "herdr" or (name == "gh" and os.environ.get("DOT_WSL_CLI_NATIVE_GH") != "1")) and BREW.exists():
        return "brew", BREW.with_name(name), None
    if name == "copilot" and (installed := npm_node()):
        node, npm, wrapper = installed
        return "npm", wrapper, (node, npm)
    path = LOCAL / name
    if name == "codex" and path.is_symlink():
        standalone = Path(os.environ.get("CODEX_HOME", HOME / ".codex")) / "packages/standalone/current/bin/codex"
        if standalone.is_file() and path.resolve() == standalone.resolve():
            return "codex-standalone", path, None
    return "native", path, None


def local_version(name, owner, path, npm):
    if not path.exists():
        return None
    if owner == "npm":
        env = {**os.environ, "PATH": f"{npm[0].parent}:{os.environ['PATH']}"}
        return version(capture([path, "--version"], env=env))
    return probe(path, name)


def managed_update(name, tag, owner, path, npm):
    if owner == "brew":
        env = {**os.environ, "HOMEBREW_API_AUTO_UPDATE_SECS": "0", "HOMEBREW_CURLRC": "1",
               "HOMEBREW_CURL_PATH": "/usr/bin/curl", "HOMEBREW_NO_ANALYTICS": "1",
               "HOMEBREW_NO_INSTALL_CLEANUP": "1", "HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK": "1"}
        env.pop("HOMEBREW_NO_AUTO_UPDATE", None)
        verb = "upgrade" if path.exists() else "install"
        subprocess.run([BREW, verb, name], check=True, env=env, timeout=600)
    elif owner == "codex-standalone":
        subprocess.run([path, "update"], check=True, timeout=600)
    else:
        node, cli = npm
        env = {**os.environ, "PATH": f"{node.parent}:{os.environ['PATH']}"}
        subprocess.run([node, cli, "install", "-g", f"@github/copilot@{tag}"],
                       check=True, env=env, timeout=600)
    installed = local_version(name, owner, path, npm)
    if not installed or installed < version(tag):
        raise ValueError("package manager did not install the requested stable release")


def replace_local(name, source, path, state):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("unexpected local executable type")
    path.parent.mkdir(parents=True, exist_ok=True)
    bundle = None
    try:
        with tempfile.TemporaryDirectory(prefix=".dot-cli-", dir=path.parent) as temp:
            staged = Path(temp) / name
            if name == "pi":
                bundle = Path(tempfile.mkdtemp(prefix=".dot-cli-pi-", dir=path.parent))
                extract_pi(source, bundle)
                executable = shlex.quote(str(bundle / "pi/pi"))
                staged.write_text(f'#!/bin/sh\nexec {executable} "$@"\n')
                staged.chmod(0o755)
            else:
                shutil.copy2(source, staged)
            if path.exists():
                backup = state / "backup"
                backup.mkdir(exist_ok=True)
                with tempfile.NamedTemporaryFile(prefix=f"{name}.", dir=backup, delete=False) as old:
                    shutil.copy2(path, old.name)
            staged.replace(path)
            bundle = None
    finally:
        if bundle is not None:
            shutil.rmtree(bundle)


def remote(host, script, *args, timeout=45):
    if script in (REMOTE_PUBLISH, REMOTE_INVENTORY):
        if any(not re.fullmatch(r"/[A-Za-z0-9_./-]+", value) or ".." in Path(value).parts
               for value in (MOUNT, DEST, BACKUP)) or DEST == BACKUP or any(
                Path(MOUNT) not in Path(value).parents for value in (DEST, BACKUP)):
            raise ValueError("Configure separate DOT_CLI_DEST and DOT_CLI_BACKUP under DOT_CLI_MOUNT")
        script = "expected_mount=" + shlex.quote(MOUNT) + "\n" + script
    command = "sh -s -- " + shlex.join(args)
    return capture(["ssh", *SSH_OPTIONS, host, command], timeout, input=script)


def parse_inventory(output, names):
    result = {}
    for line in output.splitlines():
        if line.startswith("DOT_BIN\t"):
            _, name, mode, digest, text = line.split("\t", 4)
            if name in result or (mode == "present" and not re.fullmatch(r"[a-f0-9]{64}", digest)):
                raise ValueError("invalid remote inventory")
            result[name] = (mode, digest, version(text))
    if set(result) != set(names):
        raise ValueError("remote inventory was incomplete")
    return result


def publish(host, stage, name, source, status):
    mode, digest, _ = status
    with source.open("rb") as stream:
        staged_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    subprocess.run(["scp", "-q", *SSH_OPTIONS, source, f"{host}:{stage}/{name}"],
                   check=True, timeout=120)
    try:
        remote(host, REMOTE_PUBLISH, DEST, BACKUP, stage, name, mode, digest, staged_digest)
    except subprocess.CalledProcessError as error:
        if error.returncode == 3:
            raise ValueError("VM executable changed since inventory; not overwritten") from error
        if error.returncode == 4:
            raise ValueError("staged VM executable checksum mismatch") from error
        if error.returncode == 5:
            raise ValueError("staged executable failed its VM version probe; not installed") from error
        if error.returncode == 6:
            raise ValueError("VM backup failed; live executable unchanged") from error
        if error.returncode == 7:
            raise ValueError("VM writer lock unavailable; live executable unchanged") from error
        raise


def needs_update(installed, latest, *, missing=False):
    if installed is None and not missing:
        raise ValueError("installed version could not be determined")
    return missing or installed < latest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report changes without installing")
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--remote-only", action="store_true")
    parser.add_argument("--group", choices=("daily", "rest"))
    parser.add_argument("tools", nargs="*", metavar="TOOL")
    args = parser.parse_args()
    if args.group and args.tools:
        parser.error("--group cannot be combined with explicit tool names")
    requested = tuple(dict.fromkeys(args.tools or TOOLS))
    if set(requested) - TOOLS.keys() or (args.local_only and args.remote_only):
        parser.error("unknown tools or conflicting target options")
    local_names = () if args.remote_only else (scheduled_tools(args.group) if args.group else requested)
    remote_names = () if args.local_only else (
        scheduled_tools(args.group, remote=True) if args.group else requested
    )
    names = tuple(dict.fromkeys((*local_names, *remote_names)))
    if not names:
        parser.error("no tools are scheduled for the selected target and group")
    if platform.machine() != "x86_64" or "microsoft" not in platform.release().lower():
        parser.error("this updater is supported on x86_64 WSL only")
    state = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "dotfiles/wsl-cli-updater"
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = (state / "lock").open("a")
    print("Waiting for the local CLI updater lock", flush=True)
    fcntl.flock(lock, fcntl.LOCK_EX)
    host = os.environ.get("DOT_WSL_CLI_VM_HOST", "")
    errors = 0
    inventory = {}
    stage = None
    changed = False
    if remote_names:
        try:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", host):
                raise ValueError("set DOT_WSL_CLI_VM_HOST to the trusted VM SSH hostname or alias")
            inventory = parse_inventory(remote(host, REMOTE_INVENTORY, DEST, BACKUP, *remote_names,
                                               timeout=300), remote_names)
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            print(f"VM mount not verified; no remote updates: {error}", flush=True)
            errors += 1
    try:
        for name in names:
            try:
                tag, asset = release(name)
                latest = version(tag)
            except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
                print(f"{name}: release check failed: {error}", flush=True)
                errors += 1
                continue
            with tempfile.TemporaryDirectory(prefix="dot-cli-") as directory:
                source = None
                for target in ("WSL", "VM"):
                    try:
                        if target == "WSL":
                            if name not in local_names:
                                continue
                            owner, path, npm = local_install(name)
                            install = needs_update(local_version(name, owner, path, npm),
                                                   latest, missing=not path.exists())
                        else:
                            if name not in inventory:
                                continue
                            status = inventory[name]
                            mode, _, current = status
                            if mode not in {"present", "missing"}:
                                raise ValueError("unsupported remote executable type")
                            install = needs_update(current, latest, missing=mode == "missing")
                        print(f"{target} {name}: {'needs ' if install else 'at or above '}stable {tag}", flush=True)
                        if args.check or not install:
                            continue
                        if target == "WSL" and owner != "native":
                            managed_update(name, tag, owner, path, npm)
                        else:
                            if source is None:
                                source = fetch(name, tag, asset, Path(directory))
                            if target == "WSL":
                                replace_local(name, source, path, state)
                            else:
                                if stage is None:
                                    stage = remote(host, 'set -eu\n'
                                                   'dir=$(mktemp -d /tmp/.dot-cli.XXXXXXXX)\n'
                                                   'if [ "$(stat -c %a "$dir")" != 700 ]; then\n'
                                                   '  rmdir -- "$dir"; exit 1\n'
                                                   'fi\nprintf "%s\\n" "$dir"\n').strip()
                                    if not re.fullmatch(r"/tmp/\.dot-cli\.[a-zA-Z0-9]{8}", stage):
                                        stage = None
                                        raise ValueError("unexpected remote staging directory")
                                publish(host, stage, name, source, status)
                        changed |= target == "WSL"
                        print(f"{target} {name}: installed {tag}", flush=True)
                    except (ValueError, OSError, tarfile.TarError, subprocess.SubprocessError) as error:
                        print(f"{target} {name}: update failed: {error}", flush=True)
                        errors += 1
    finally:
        if stage:
            try:
                remote(host, 'dir=$1; shift; for name do rm -f -- "$dir/$name"; done; rmdir -- "$dir"\n',
                       stage, *remote_names)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"VM staging cleanup failed: {error}", flush=True)
                errors += 1
    if changed:
        audit = Path(__file__).resolve().with_name("audit-updated-processes.py")
        try:
            report = json.loads(capture(["python3", audit], timeout=60))
            print(f"Process audit: {len(report['stale_processes'])} stale WSL processes; "
                  f"{report['unreadable_processes']} inaccessible. No processes restarted.")
        except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
            print(f"Process audit failed; existing sessions may need reopening: {error}", flush=True)
            errors += 1
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
