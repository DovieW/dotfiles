"""Client for the optional Android Mods Bluetooth handoff."""

import http.client
import json
import os
from pathlib import Path
import re


def handoff_config():
    config_dir = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        config = json.loads((config_dir / "instant-connect/phone-handoff.json").read_text())
    except FileNotFoundError:
        return {}
    if not isinstance(config, dict):
        raise ValueError("Invalid phone handoff settings")
    return config


def request_android_mods(config, action, address):
    host, port, token = config["host"], config["port"], config["token"]
    if (
        not isinstance(host, str)
        or not re.fullmatch(r"(?:[a-zA-Z0-9-]+\.){2,}ts\.net", host)
        or type(port) is not int
        or not 1 <= port <= 65535
        or not isinstance(token, str)
        or not re.fullmatch(r"[!-~]+", token)
    ):
        raise ValueError("Invalid Android Mods endpoint or token")

    expected = {"release": "disconnected", "connect": "connected"}[action]
    if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", address):
        raise ValueError("Invalid Bluetooth address")
    connection = http.client.HTTPConnection(host, port, timeout=12)
    try:
        connection.request(
            "POST", f"/v1/bluetooth/{action}",
            body=json.dumps({"address": address.upper()}),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        )
        with connection.getresponse() as response:
            if response.status != 200:
                raise ValueError(f"Android Mods returned HTTP {response.status}")
            state = json.loads(response.read(1024))["state"]
            if state not in (expected, "not_paired"):
                raise ValueError(f"Android Mods did not confirm {expected}")
            return state
    finally:
        connection.close()
