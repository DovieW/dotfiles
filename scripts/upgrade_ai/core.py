"""Interactive manual maintenance with an optional site-specific adapter."""

import argparse
import concurrent.futures as cf
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

import probe

ROOT = Path(__file__).resolve().parents[1]
STATE = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state")) / "upgrade-ai"
SPEC = importlib.util.spec_from_file_location("updater", ROOT / "wsl-cli-updater.py")
up = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(up)
AI = ("rex-desktop", "rex", "codex", "copilot", "opencode")
EXTRAS = tuple(k for k in up.TOOLS if k not in (*AI, "claude"))
COLOR = (
    sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.getenv("TERM") != "dumb"
)


class Issue(Exception):
    pass


class MaintenanceBusy(Issue):
    pass


@contextmanager
def maintenance_lock(host=None):
    """Serialize changes, leaving menus, previews and idle observation unlocked."""
    directory = STATE.parent / "dotfiles/wsl-cli-updater"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with ExitStack() as stack:

        def acquire(name, mode):
            file = stack.enter_context((directory / name).open("a"))
            try:
                fcntl.flock(file, mode | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise MaintenanceBusy(
                    "Maintenance in progress. Close any older picker or retry after the change finishes."
                ) from exc

        # Package installs and rollback exclude the legacy updater and all
        # activations. Independent hosts may restart at the same time.
        acquire("lock", fcntl.LOCK_EX if host is None else fcntl.LOCK_SH)
        if host is not None:
            check(re.fullmatch(r"[a-zA-Z0-9_-]+", host), "invalid maintenance host")
            acquire("activate-" + host + ".lock", fcntl.LOCK_EX)
        yield


def check(ok, message):
    if not ok:
        raise Issue(message)


def clean(value):
    return "".join(c if c.isprintable() else " " for c in str(value))


def say(text, code="36"):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def key(v):
    match = re.fullmatch(
        r"(\d+)\.(\d+)\.(\d+)(?:-(preview|rc|beta|alpha)\.?(\d+))?", v or ""
    )
    check(match, "unknown version format")
    return (
        *map(int, match.groups()[:3]),
        {"alpha": 0, "beta": 1, "preview": 2, "rc": 3, None: 4}[match[4]],
        int(match[5] or 0),
    )


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        json.dump(data, f)
    os.replace(f.name, path)


def manifest():
    m = json.loads(
        up.capture(
            [
                *up.CURL,
                "--max-time",
                "15",
                "https://blob.superlogical.com/api/releases/rex/stable",
            ]
        )
    )
    check(m["product"] == "rex" and m["channel"] == "stable", "unexpected Rex channel")
    check(re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", m["version"]), "unexpected Rex version")
    check(re.fullmatch(r"[0-9a-f]{40}", m["commit"]), "unexpected Rex commit")
    return m


def release(name, refresh=False):
    cache = STATE / "releases" / (name + ".json")
    try:
        if (
            not refresh
            and cache.is_file()
            and 0 <= time.time() - cache.stat().st_mtime < 900
        ):
            cached = json.loads(cache.read_bytes())
            if name != "rex" or cached.get("channel") == "stable":
                return cached
        if name == "rex":
            m = manifest()
            info = dict(
                latest=m["version"],
                date=m["createdAt"][:10],
                url="https://www.superlogical.com/rex/changelog",
                channel="stable",
            )
        elif name == "rex-desktop":
            return dict(
                latest=None,
                channel="preview",
                url="https://www.superlogical.com/rex/changelog",
            )
        else:
            repo = up.TOOLS[name][0]
            data = json.loads(
                up.capture(
                    [
                        "gh",
                        "api",
                        "repos/" + repo + "/releases/latest",
                        "--jq",
                        "{tag:.tag_name,date:.published_at,url:.html_url,pre:.prerelease,draft:.draft,body:.body}",
                    ],
                    timeout=22,
                )
            )
            version = data["tag"].removeprefix("rust-").removeprefix("v")
            check(
                not data["pre"] and not data["draft"] and key(version)[3] == 4,
                "not stable",
            )
            info = dict(
                latest=version,
                date=data["date"][:10],
                url=data["url"],
                channel="stable",
                notes=clean(data["body"] or "")[:1800],
            )
        write(cache, info)
        return info
    except Exception:
        return dict(latest=None, release_error="release check failed")


def classify(row):
    v = row.get("installed")
    live = row.get("running")
    latest = row.get("latest")
    actions = []
    if row.get("error") or not v:
        return ["unknown"]
    try:
        if latest:
            delta = key(latest) > key(v)
            if delta:
                actions.append("update")
            elif key(latest) < key(v):
                actions.append("ahead")
        elif row["tool"] == "rex-desktop":
            actions.append("check in app")
        else:
            actions.append("unknown")
        if live == "unknown":
            actions.append("unverified")
        elif live and live != "inactive":
            if key(live) > key(v):
                actions.append("newer runtime")
            elif live != v or row.get("managed") not in (None, v):
                actions.append("activate")
        if row.get("warning"):
            actions.append("review")
    except Issue:
        actions.append("unknown")
    return list(dict.fromkeys(actions)) or ["current"]


def local_specs(names):
    specs = {}
    for n in names:
        if n == "rex-desktop":
            continue
        owner, path, _ = up.local_install(n)
        if not path.exists() and (other := shutil.which(n)):
            path = Path(other)
            owner = "unmanaged"
        if owner == "native" and path.is_symlink():
            owner = "unmanaged"
        specs[n] = dict(path=str(path), owner=owner)
    return specs


def local(names):
    data = probe.inventory(local_specs(names))
    for row in data["rows"]:
        if row["tool"] == "opencode" and row.get("runtime_source"):
            row["warning"] = "service record only"
    return data


def gather(site, hosts, names, refresh=False):
    with cf.ThreadPoolExecutor(8) as pool:
        queries = {h: pool.submit(site.inventory, h, names) for h in hosts}
        releases = {n: pool.submit(release, n, refresh) for n in names}
        result = []
        for h, query in queries.items():
            try:
                data = query.result()
            except Exception as e:
                data = dict(
                    rows=[
                        dict(
                            tool=n,
                            error=str(e)
                            if isinstance(e, Issue)
                            else "host probe failed",
                            installed=None,
                        )
                        for n in names
                    ]
                )
            for row in data["rows"]:
                n = row["tool"]
                row.update(host=h, free=data.get("free"), **releases[n].result())
                row["state"] = classify(row)
                result.append(row)
    return result


def table(rows):
    print(
        say(
            "\n  AI maintenance   ·   "
            + datetime.datetime.now().strftime("%a %d %b  %H:%M"),
            "1;36",
        )
    )
    if not rows:
        print("  No matching installations")
        return
    print(
        "  "
        + "   ·   ".join(
            f"{sum(k in r['state'] for r in rows)} {k}"
            for k in ("current", "update", "activate", "unknown", "review")
        )
    )
    width = shutil.get_terminal_size().columns
    for h in dict.fromkeys(r["host"] for r in rows):
        group = [r for r in rows if r["host"] == h]
        free = group[0].get("free")
        print(
            say(
                "\n  "
                + h.upper()
                + ("   ·   %.1f GiB free" % (free / 2**30) if free else ""),
                "1",
            )
        )
        layout = "  {:<13} {:<16} {:<16} {:<16} {}"
        if width >= 80:
            print(
                say(
                    layout.format(
                        "Tool", "Installed", "Running", "Latest", "Next step"
                    ),
                    "2",
                )
            )
        for r in group:
            status = " · ".join(r["state"])
            label = r.get("error") or status
            color = (
                "32" if status == "current" else "31" if "unknown" in status else "33"
            )
            vals = [r.get(k) or "—" for k in ["tool", "installed", "running", "latest"]]
            if width >= 80:
                print(layout.format(*vals, say(label, color)))
            else:
                print(
                    "  "
                    + vals[0]
                    + "   "
                    + say(label, color)
                    + "\n    installed %s · live %s · latest %s" % tuple(vals[1:])
                )
            if r.get("managed") and r["managed"] != r["installed"]:
                print("    Managed daemon package " + clean(r["managed"]))
            if r.get("shared"):
                print(say("    Shared installation · affects other users", "33"))
            for k in ("warning", "release_error", "detail"):
                if r.get(k):
                    print("    " + clean(r[k]))
    print()


def pick(title, choices, multi=False):
    if not choices:
        return []
    check(sys.stdin.isatty() and sys.stdout.isatty(), "selection requires a terminal")
    items = [f"{i + 1:2}  {clean(v)}" for i, v in enumerate(choices)]
    if shutil.which("fzf") and os.getenv("TERM") != "dumb":
        env = {
            **os.environ,
            "FZF_DEFAULT_OPTS": "",
            "FZF_DEFAULT_OPTS_FILE": "/dev/null",
        }
        out = subprocess.run(
            [
                "fzf",
                "--height=12",
                "--layout=reverse",
                "--border",
                "--no-sort",
                "--prompt",
                title + " › ",
                "--header",
                "Tab select · Enter accept · Esc back"
                if multi
                else "Enter select · Esc back",
                *(["--multi"] if multi else []),
            ],
            text=True,
            input="\n".join(items),
            stdout=subprocess.PIPE,
            env=env,
        )
        return (
            [items.index(x) for x in out.stdout.splitlines() if x in items]
            if not out.returncode
            else []
        )
    print("\n".join(items))
    raw = input(title + " (numbers separated by spaces, blank to cancel) › ").split()
    return list(
        dict.fromkeys(
            int(x) - 1
            for x in (raw if multi else raw[:1])
            if x.isdecimal() and 1 <= int(x) <= len(items)
        )
    )


def confirm(message, phrase):
    check(sys.stdin.isatty() and sys.stdout.isatty(), "changes require a terminal")
    return input(f"{message}\nType {phrase} to confirm › ").strip() == phrase


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rex_files(version, directory, metadata=None):
    m = metadata or manifest()
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine())
    check(m["version"] == version and arch, "Rex release changed or unsupported CPU")
    filename = f"rex-linux-{arch}.tar.gz"
    a = next(x for x in m["artifacts"] if x["filename"] == filename)
    check(
        a["downloadUrl"] == f"https://blob.superlogical.com/download/rex/stable/{m['commit']}/{filename}",
        "unexpected artifact URL",
    )
    archive = directory / "rex.tgz"
    up.capture(
        [*up.CURL, "--max-time", "180", "-o", archive, a["downloadUrl"]], timeout=190
    )
    check(digest(archive) == a["sha256"], "Rex checksum mismatch")
    files = []
    with tarfile.open(archive) as tar:
        for member in tar:
            name = Path(member.name).name
            if member.isfile() and name in ("rex", "rex-net-pair", "rex-net-tailscale"):
                dest = directory / name
                with dest.open("xb") as f:
                    shutil.copyfileobj(tar.extractfile(member), f)
                dest.chmod(0o755)
                files.append(dest)
    check(
        probe.sem(probe.run(directory / "rex", "version")) == version,
        "Rex executable mismatch",
    )
    return sorted(files, key=lambda x: x.name == "rex")


def backup(path, tool, version):
    dest = STATE / "backups" / tool / (str(time.time_ns()) + "-" + version)
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copy2(path, dest)
    write(
        dest.with_suffix(dest.suffix + ".json"),
        dict(tool=tool, version=version, sha256=digest(dest), path=str(path)),
    )
    return dest


def local_update(row):
    n = row["tool"]
    v = row["latest"]
    path = Path(row["path"])
    owner, expected, npm = up.local_install(n)
    check(owner == row["owner"] and path == expected, "owner changed")
    check(
        platform.machine() == "x86_64" or owner != "native", "unsupported architecture"
    )
    if n == "rex":
        with tempfile.TemporaryDirectory() as d:
            files = rex_files(v, Path(d))
            for f in files:
                target = path.parent / f.name
                check(not target.is_symlink(), "unexpected symlink")
                if target.exists():
                    backup(target, f.name, row["installed"])
                up.replace_local(f.name, f, target, STATE)
        return
    if owner != "native":
        up.managed_update(n, v, owner, path, npm)
        return
    tag, asset = up.release(n)
    check(tag == v, "release changed")
    check(asset.get("digest"), "missing release checksum")
    with tempfile.TemporaryDirectory() as d:
        source = up.fetch(n, v, asset, Path(d))
        backup(path, n, row["installed"])
        up.replace_local(n, source, path, STATE)


def audit():
    try:
        report = json.loads(
            up.capture(
                [sys.executable, ROOT / "audit-updated-processes.py"], timeout=60
            )
        )
        print(
            "Local process audit ·",
            len(report["stale_processes"]),
            "stale ·",
            report["unreadable_processes"],
            "inaccessible · reboot marker",
            report["reboot_required"],
        )
        for p in report["stale_processes"]:
            if p["uid"] == os.getuid():
                print(
                    clean(
                        f"  Reopen {p['program']} ({p['pid']}) · {', '.join(p['reasons'])}"
                    )
                )
    except Exception:
        print("Local process audit unavailable · check existing sessions manually.")


def journal(action, row, status):
    entry = dict(
        time=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        action=action,
        status=status,
    )
    entry.update({k: row.get(k) for k in ("host", "tool", "installed", "latest")})
    write(STATE / "history" / f"{time.time_ns()}.json", entry)


def history():
    return [
        json.loads(p.read_bytes())
        for p in sorted((STATE / "history").glob("*.json"), reverse=True)[:50]
    ]


def rollback(site):
    items = []
    for file in sorted((STATE / "backups").glob("*/*.json"), reverse=True):
        entry = json.loads(file.read_bytes())
        if entry["tool"] in (*AI, *EXTRAS):
            items.append((entry, file.with_suffix("")))
    print(
        "Local native backups only. Use the package manager for managed installs. Shared rollback requires a separate review."
    )
    if not items:
        print("No local backups yet.")
        return
    for i in pick(
        "Restore", [f"{r['tool']}  {r['version']}  {f.name}" for r, f in items]
    ):
        r, f = items[i]
        n = r["tool"]
        target = Path(r["path"])
        check(n in up.TOOLS or n == "rex", "unsupported backup")
        check(
            target == up.LOCAL / n
            and not target.is_symlink()
            and f.is_file()
            and not f.is_symlink()
            and digest(f) == r["sha256"],
            "backup or destination changed",
        )
        before = probe.sem(
            probe.run(target, "version" if n in ("rex", "jira") else "--version")
        )
        check(
            before
            and probe.sem(
                probe.run(f, "version" if n in ("rex", "jira") else "--version")
            )
            == r["version"],
            "backup version mismatch",
        )
        current_digest = digest(target)
        if not confirm(
            f"Replace local {n} {before} with {r['version']}? Live services stay running.",
            "restore",
        ):
            continue
        with maintenance_lock():
            check(
                not target.is_symlink()
                and not f.is_symlink()
                and digest(target) == current_digest
                and digest(f) == r["sha256"],
                "backup or destination changed during review",
            )
            backup(target, n, before)
            up.replace_local("launcher" if n == "pi" else n, f, target, STATE)
            check(
                probe.sem(
                    probe.run(
                        target, "version" if n in ("rex", "jira") else "--version"
                    )
                )
                == r["version"],
                "restore failed",
            )
            audit()
            journal(
                "rollback",
                dict(host=site.hosts[0], tool=n, installed=before, latest=r["version"]),
                "verified",
            )


def label(row):
    return f"{row['host']:9} {row['tool']:13} {row.get('installed') or '?'} → {row.get('latest') or '?'}  {row.get('owner', '')}"


def apply(site, rows, recommended=False):
    candidates = [
        r
        for r in rows
        if ("update" in r["state"] or "check in app" in r["state"])
        and r.get("owner") != "unmanaged"
        and not r.get("warning")
    ]
    if recommended:
        candidates = [
            r
            for r in candidates
            if r["tool"] in AI
            and not r.get("shared")
            and "unverified" not in r["state"]
            and "newer runtime" not in r["state"]
            and "update" in r["state"]
        ]
    if not candidates:
        print("No eligible updates. Review unknown or blocked entries in status.")
        return 0
    selected = (
        candidates
        if recommended
        else [
            candidates[i] for i in pick("Updates", [label(r) for r in candidates], True)
        ]
    )
    errors = 0
    changed = set()
    for shared in (False, True):
        batch = [r for r in selected if bool(r.get("shared")) == shared]
        if not batch:
            continue
        for r in batch:
            print("  " + label(r) + "   " + r["path"])
            if r.get("detail"):
                print("    " + r["detail"])
        if not confirm(
            "Publish to the shared mount for ALL users?"
            if shared
            else "Install these updates? Services and terminals are separate.",
            "publish" if shared else "install",
        ):
            continue
        with maintenance_lock():
            for r in batch:
                journal("install", r, "started")
                try:
                    n = r["tool"]
                    host = r["host"]
                    fresh = site.inventory(host, [n])
                    current = next(t for t in fresh["rows"] if t["tool"] == n)
                    check(
                        all(
                            current.get(k) == r.get(k)
                            for k in (
                                "path",
                                "stamp",
                                "installed",
                                "owner",
                                "shared",
                                "warning",
                            )
                        ),
                        "inventory changed; refresh",
                    )
                    check(fresh["free"] > 1024**3, "less than 1 GiB free")
                    print("  Installing " + label(r), flush=True)
                    changed.add(host)
                    message = site.install(r)
                    if not message:
                        actual = next(
                            t
                            for t in site.inventory(host, [n])["rows"]
                            if t["tool"] == n
                        )
                        check(
                            actual["installed"] == r["latest"],
                            "installed version differs; refresh before retry",
                        )
                    message = message or "verified"
                    print("  " + say(message, "32"))
                    journal("install", r, message)
                except Exception as e:
                    errors += 1
                    reason = (
                        str(e)
                        if isinstance(e, Issue)
                        else type(e).__name__
                        + "; verify provider, connectivity and permissions"
                    )
                    journal("install", r, "failed: " + reason)
                    print("  " + say("Failed · " + reason, "31"))
                    if shared:
                        break
    if site.hosts[0] in changed:
        audit()
    if changed:
        print(
            "Rechecking installed and running versions. Existing chats may still need reopening."
        )
        table(gather(site, [h for h in site.hosts if h in changed], AI))
    return errors


def display_sessions(site, view, interactive):
    for h, group in view.items():
        print(say("  " + h.upper(), "1;36"))
        if not isinstance(group, list):
            print("    unavailable")
            continue
        if not group:
            print("    No tracked sessions")
        for s in group:
            state = (
                "ready"
                if s.get("eligible")
                else s.get("reason") or s.get("state", "unknown")
            )
            print(
                clean(
                    "    {:8} {:12} {:22} {}".format(
                        s.get("block") or str(s.get("pid", "")),
                        s["tool"],
                        state,
                        s.get("title", ""),
                    )
                )
            )
    if interactive and hasattr(site, "roll_selected"):
        site.roll_selected(view)


def notes_since(rows):
    for name in dict.fromkeys(r["tool"] for r in rows):
        group = [r for r in rows if r["tool"] == name]
        latest = group[0]
        print(say(name, "1;36"), clean(latest.get("url", "")))
        versions = [r["installed"] for r in group if "update" in r["state"]]
        if versions and name in up.TOOLS:
            try:
                oldest = min(map(key, versions))
                data = json.loads(
                    up.capture(
                        [
                            "gh",
                            "api",
                            "repos/" + up.TOOLS[name][0] + "/releases?per_page=50",
                            "--jq",
                            "[.[]|select(.draft==false and .prerelease==false)|{tag:.tag_name,url:.html_url,body:.body}]",
                        ],
                        timeout=25,
                    )
                )
                for item in data:
                    v = item["tag"].removeprefix("rust-").removeprefix("v")
                    if not re.fullmatch(r"\d+\.\d+\.\d+", v):
                        continue
                    if oldest < key(v) <= key(latest["latest"]):
                        print(
                            "  " + v,
                            clean(item["url"]),
                            "\n  " + clean(item["body"] or "")[:800],
                        )
                if not any(x["tag"].endswith(latest["latest"]) for x in data):
                    print(clean(latest.get("notes", "")))
                print("  Showing stable releases within the latest 50 entries.")
                continue
            except Exception:
                print("  Release history unavailable.")
        print(
            clean(
                latest.get("notes")
                or latest.get("release_error")
                or "See vendor changelog."
            )
        )


def details(rows):
    for r in rows:
        print(
            json.dumps(
                {k: v for k, v in r.items() if k != "notes"},
                indent=2,
                ensure_ascii=False,
            )
        )


class Local:
    hosts = ("local",)

    def inventory(self, h, names):
        return local(names)

    def install(self, row):
        return local_update(row)

    def doctor(self, hosts):
        return {tool: bool(shutil.which(tool)) for tool in ("gh", "curl", "fzf", "git")}

    def sessions(self, hosts):
        return {h: probe.processes() for h in hosts}

    def activate(self, hosts, rows, recover=False):
        print(
            "Local Linux: reopen old terminals manually. Site-managed service restarts require an adapter."
        )
        for r in rows:
            if "activate" in r["state"]:
                print(label(r))


def main(site=None):
    site = site or Local()
    parser = argparse.ArgumentParser(
        prog="upgrade-ai",
        description="Review releases, install selected updates and activate separately.",
    )
    parser.add_argument(
        "action",
        nargs="?",
        default="menu",
        choices=[
            "menu",
            "status",
            "update",
            "activate",
            "sessions",
            "doctor",
            "history",
            "recover",
            "rollback",
            "notes",
        ],
    )
    parser.add_argument("tool", nargs="?", metavar="TOOL")
    parser.add_argument("--host", choices=site.hosts)
    parser.add_argument("--all", action="store_true", help="include developer tools")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    if args.tool and args.tool not in (*AI, *EXTRAS):
        parser.error("unknown tool")
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    action = args.action
    if action == "menu" and (not interactive or args.json):
        action = "status"
    if args.json and action not in ("status", "sessions", "history", "doctor", "notes"):
        parser.error("JSON is read-only")
    if not interactive and action in ("activate", "update", "recover", "rollback"):
        parser.error("changes require an interactive terminal")
    if args.host and action == "rollback" and args.host != site.hosts[0]:
        parser.error("rollback is local only")
    hosts = [args.host] if args.host else site.hosts
    names = (args.tool,) if args.tool else (*AI, *EXTRAS) if args.all else AI
    STATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    refresh = args.refresh
    while True:
        if action in ("status", "update", "menu", "notes", "activate"):
            if interactive and not args.json:
                print("  Checking " + ", ".join(hosts) + " …", flush=True)
            rows = gather(site, hosts, names, refresh)
            refresh = False
            if not args.json and action != "notes":
                table(rows)
        choice = action
        if action == "menu":
            options = [
                "Upgrade recommended · excludes shared installs",
                "Choose upgrades",
                "Activate pending updates",
                "Running sessions",
                "Details and paths",
                "Release notes",
                "Configuration and health",
                "Developer tools",
                "History",
                "Recovery",
                "Rollback",
                "Refresh",
                "Quit",
            ]
            i = pick("Maintenance", options)
            if not i or i[0] == 12:
                return 0
            choice = [
                "recommended",
                "update",
                "activate",
                "sessions",
                "details",
                "notes",
                "doctor",
                "extras",
                "history",
                "recover",
                "rollback",
                "refresh",
            ][i[0]]
        result = None
        if choice == "status":
            result = rows
        elif choice == "notes":
            if args.json:
                result = rows
            else:
                notes_since(rows)
        elif choice == "refresh":
            refresh = True
            continue
        elif choice == "details":
            for i in pick("Details", [label(r) for r in rows]):
                details([rows[i]])
        elif choice == "extras":
            extra = gather(site, hosts, EXTRAS)
            table(extra)
            apply(site, extra)
        elif choice in ("recommended", "update"):
            errors = apply(site, rows, choice == "recommended")
            if action != "menu":
                return int(bool(errors))
        elif choice in ("activate", "recover"):
            site.activate(
                hosts, rows if choice == "activate" else [], choice == "recover"
            )
        elif choice == "sessions":
            result = site.sessions(hosts)
        elif choice == "doctor":
            result = site.doctor(hosts)
        elif choice == "history":
            result = history()
        elif choice == "rollback":
            if args.host and args.host != site.hosts[0]:
                print("Rollback is local only.")
            else:
                rollback(site)
        if result is not None:
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
            elif choice == "sessions":
                display_sessions(site, result, action == "menu")
            elif choice == "history":
                if not result:
                    print("No maintenance recorded.")
                for item in result:
                    print(
                        clean(
                            "  ".join(
                                str(item[k] or "")
                                for k in ("time", "host", "tool", "action", "status")
                            )
                        )
                    )
            elif choice == "doctor":

                def show(mapping, indent="  "):
                    for k, v in mapping.items():
                        if isinstance(v, dict):
                            print(indent + say(str(k), "1;36"))
                            show(v, indent + "  ")
                        else:
                            print(
                                indent
                                + str(k).ljust(32)
                                + clean(
                                    ", ".join(map(str, v))
                                    if isinstance(v, list) and v
                                    else "none"
                                    if v == []
                                    else v
                                )
                            )

                show(result)
            elif choice != "status":
                for k, v in (
                    result.items() if isinstance(result, dict) else enumerate(result)
                ):
                    print(
                        say(str(k), "1;36"), json.dumps(v, ensure_ascii=False, indent=2)
                    )
        if action != "menu":
            return 0
        input("\nEnter to return › ")


def start(site=None):
    try:
        sys.exit(main(site))
    except (KeyboardInterrupt, EOFError):
        sys.exit(130)
    except Issue as e:
        sys.exit(str(e))
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        sys.exit(
            type(e).__name__
            + " · operation incomplete. Check connectivity and recovery records."
        )


if __name__ == "__main__":
    start()
