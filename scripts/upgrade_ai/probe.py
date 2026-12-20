"""Read-only inventory. Also sent over stdin to a host's isolated Python."""

import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home()
WIN = os.name == "nt"
SEM = r"(?<![\d.])\d+\.\d+\.\d+(?:-[a-zA-Z][\w.-]*)?"


def run(*args):
    return subprocess.check_output(
        args, stderr=subprocess.DEVNULL, timeout=12, encoding="utf8", errors="replace"
    ).strip()


def sem(text):
    match = re.search(SEM, text)
    return match[0] if match else None


def paths(name):
    found = []
    for folder in os.get_exec_path():
        path = shutil.which(name, path=folder)
        if path and path not in found:
            found.append(path)
    return found


def identify(name, spec):
    exe = Path(spec["path"]).expanduser()
    row = dict(
        spec, tool=name, path=str(exe), installed=None, running=None, paths=paths(name)
    )
    try:
        if not exe.is_file():
            return dict(row, error="missing executable")
        row["stamp"] = [exe.stat().st_size, exe.stat().st_mtime_ns]
        if spec.get("manifest"):
            row["installed"] = sem(
                json.loads(Path(spec["manifest"]).expanduser().read_bytes())["version"]
            )
        elif name == "rex-desktop":
            import mmap

            with (
                exe.open("rb") as f,
                mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data,
            ):
                versions = set(re.findall(rb"\d+\.\d+\.\d+-preview\.\d+", data))
                if len(versions) == 1:
                    row["installed"] = versions.pop().decode()
            with (exe.parent / "data/log.txt").open("rb") as f:
                row["last_launch"] = sem(f.readline(256).decode())
        else:
            row["installed"] = sem(
                run(str(exe), "version" if name in ("rex", "jira") else "--version")
            )
        if not row["installed"]:
            row["error"] = "unrecognized version"
        if not WIN and row["paths"] and not exe.samefile(row["paths"][0]):
            row["warning"] = "shadowed on PATH"
        if name == "rex":
            # Even --autostart=false can activate a systemd socket.
            if not WIN and not any(p["tool"] == "rex" for p in processes()):
                row["running"] = "inactive"
            else:
                data = json.loads(
                    run(exe, "--autostart=false", "server", "status", "--json")
                )
                row.update(
                    running=data["rex_version"],
                    pid=data["pid"],
                    api=data["api_revision"],
                    sessions=data["session_count"],
                )
            row["helpers"] = {
                k: (exe.parent / ("rex-net-" + k + (".exe" if WIN else ""))).is_file()
                for k in ("pair", "tailscale")
            }
        if name == "codex":
            pidfile = HOME / ".codex/app-server-daemon/daemon.pid"
            if not pidfile.is_file():
                row["running"] = "inactive"
            elif stale_pid(pidfile):
                row.update(running="inactive", detail="Stale daemon PID file")
            else:
                d = json.loads(run(exe, "app-server", "daemon", "version"))
                row["running"] = (
                    d["appServerVersion"] if d["status"] == "running" else "inactive"
                )
                row["managed"] = d.get("managedCodexVersion")
        if name == "opencode":
            p = HOME / ".local/state/opencode/service.json"
            row["running"] = "inactive"
            if p.is_file():
                d = json.loads(p.read_bytes())
                if WIN or Path("/proc", str(int(d["pid"]))).exists():
                    row["running"] = d["version"]
                    row["runtime_source"] = "service record"
                    row["pid"] = d["pid"]
    except Exception:
        if row["installed"]:
            row["running"] = "unknown"
        else:
            row["error"] = "version unavailable"
    return row


def inventory(specs):
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda k: identify(k, specs[k]), specs))
    return dict(rows=rows, free=shutil.disk_usage(HOME).free)


def stale_pid(path):
    try:
        entry = json.loads(path.read_bytes())
        pid = int(entry["pid"] if isinstance(entry, dict) else entry)
        if not 0 < pid < 2**32:
            return False
        if not WIN:
            return not Path("/proc", str(pid)).exists()
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = ctypes.c_void_p
        handle = kernel.OpenProcess(0x101000, False, pid)
        if not handle:
            return ctypes.get_last_error() == 87
        try:
            return kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 0
        finally:
            kernel.CloseHandle(ctypes.c_void_p(handle))
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return False


def processes():
    result = []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            name = (proc / "comm").read_text().strip()
            if name not in ("copilot", "copilot-ahp", "codex", "rex", "opencode"):
                continue
            result.append(
                dict(
                    tool=name,
                    pid=int(proc.name),
                    state="replaced"
                    if os.readlink(proc / "exe").endswith(" (deleted)")
                    else "running",
                )
            )
        except OSError:
            continue
    return result
