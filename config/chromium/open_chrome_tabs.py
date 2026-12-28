"""Open simple links in an existing Chrome without invoking ProcessSingleton."""

import json
import os
from pathlib import Path
import re
import socket
import sys
from urllib.parse import urlsplit

# The launcher may start Chrome only when the request isn't for us.
PASS_THROUGH = 42


def request(args):
    window = args[:1] == ["--new-window"]
    urls = args[1:] if window or args[:1] == ["--new-tab"] else args
    if not urls:
        return None
    for url in urls:
        parsed = urlsplit(url)
        if parsed.scheme in ("http", "https") and parsed.hostname:
            continue
        if parsed.scheme == "file" and not parsed.netloc and parsed.path.startswith("/"):
            continue
        return None
    return window, urls


def owner(root):
    try:
        host, pid = (root / "SingletonLock").readlink().name.rsplit("-", 1)
        if host != socket.gethostname() or not pid.isdecimal():
            return None
        proc = Path("/proc") / pid
        if proc.stat().st_uid != os.getuid():
            return None
        if str((proc / "exe").readlink()).removesuffix(" (deleted)") == "/opt/google/chrome/chrome":
            return proc
    except FileNotFoundError:
        pass
    return None


def owns_port(proc, port):
    # A stale DevToolsActivePort can point at an unrelated browser or service.
    inodes = set()
    for line in (proc / "net/tcp").read_text().splitlines()[1:]:
        fields = line.split()
        if fields[1] == f"0100007F:{port:04X}" and fields[3] == "0A":
            inodes.add(f"socket:[{fields[9]}]")
    for fd in (proc / "fd").iterdir():
        try:
            if str(fd.readlink()) in inodes:
                return True
        except FileNotFoundError:
            continue
    return False


def open_tabs(ws, window, urls):
    for number, url in enumerate(urls, 1):
        params = {"url": url, "newWindow": window and number == 1}
        ws.send(json.dumps({"id": number, "method": "Target.createTarget", "params": params}))
        reply = json.loads(ws.recv(timeout=5))
        if reply.get("id") != number or not reply.get("result", {}).get("targetId"):
            raise RuntimeError("Chrome did not confirm the tab")


def main(args, root):
    links = request(args)
    if not links:
        return PASS_THROUGH
    proc = owner(root)
    if not proc or not (root / "DevToolsActivePort").exists():
        return PASS_THROUGH
    from websockets.sync.client import connect

    port, path = (root / "DevToolsActivePort").read_text().splitlines()
    if not port.isdecimal() or not re.fullmatch(r"/devtools/browser/[a-fA-F0-9-]+", path):
        raise ValueError("invalid Chrome endpoint")
    with socket.create_connection(("127.0.0.1", int(port)), timeout=3) as sock:
        if not owns_port(proc, int(port)):
            raise RuntimeError("unverified Chrome endpoint")
        with connect(f"ws://127.0.0.1:{port}{path}", sock=sock, open_timeout=8, close_timeout=1) as ws:
            open_tabs(ws, *links)
    return 0


if __name__ == "__main__":
    try:
        base = os.environ.get("CHROME_CONFIG_HOME") or os.environ.get("XDG_CONFIG_HOME")
        config = Path(base) if base else Path.home() / ".config"
        profile = Path(os.environ.get("CHROME_USER_DATA_DIR") or config / "google-chrome")
        sys.exit(main(sys.argv[1:], profile))
    except Exception as error:
        # Never retry an uncertain delivery by launching another Chrome.
        sys.exit(f"Chrome tab request failed ({type(error).__name__}). Check Chrome and its debugging permission.")
