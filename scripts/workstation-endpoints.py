#!/usr/bin/env python3
"""Resolve the user's optional machine names without storing personal endpoints in dotfiles."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys


def endpoints():
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    path = config / "dotfiles/endpoints.json"
    try:
        if path.is_file():
            data = json.loads(path.read_text())
        else:
            cli = next((p for p in (Path.home() / ".local/bin/homelab",
                                    Path.home() / "repos/homelab/bin/homelab",
                                    Path.home() / "repos/homelab-infra/bin/homelab")
                        if p.is_file() and os.access(p, os.X_OK)), None)
            if cli is None:
                return {}
            data = json.loads(subprocess.check_output([str(cli), "hosts", "--json"], timeout=10))
        if not isinstance(data, dict):
            raise ValueError
        result = {}
        for alias in ("desktop", "laptop", "nas"):
            if alias not in data:
                continue
            peer = data[alias]
            host = peer["ansible_host"]
            if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.[a-z0-9][a-z0-9-]{0,62}\.ts\.net", host):
                raise ValueError
            result[alias] = {"host": host}
            if alias != "nas":
                user = peer["ansible_user"]
                if not re.fullmatch(r"[a-z_][a-z_0-9-]{0,31}", user):
                    raise ValueError
                result[alias]["user"] = user
        if len({v["host"] for v in result.values()}) != len(result):
            raise ValueError
        return result
    except (KeyError, ValueError, TypeError, OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Check homelab hosts or your private dotfiles/endpoints.json.") from exc


if __name__ == "__main__":
    try:
        peer = endpoints()["desktop"]
    except (ValueError, KeyError):
        sys.exit("Set the desktop in homelab or dotfiles/endpoints.json, or give krdp-client an explicit host.")
    print(peer["user"], peer["host"])
