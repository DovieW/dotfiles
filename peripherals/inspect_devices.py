#!/usr/bin/env python3
"""Report known Linux HID devices and compare readable mouse settings."""

import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent


def inventory(bus):
    # A single USB device can expose several HID interfaces. Only return
    # allowlisted identifiers, never unique IDs, pairing data or input events.
    present = set()
    for entry in bus.iterdir():
        match = re.fullmatch(r"([0-9a-fA-F:]{14})\.[0-9a-fA-F]+", entry.name)
        if match:
            present.add(match[1].lower())
    return {
        key: {**record, "detected": sorted(present.intersection(record["hid"]))}
        for key, record in json.loads((ROOT / "devices.json").read_text()).items()
    }


def ratbag(name, *args):
    return subprocess.run(
        ["ratbagctl", name, *map(str, args)],
        env={**os.environ, "LC_ALL": "C"},
        capture_output=True, check=True, text=True, timeout=5,
    ).stdout.strip()


def compare_mouse(record, baseline):
    name = record["ratbag"]
    model = re.search(r"Model:\s+(usb|bluetooth):(\w+:\w+):", ratbag(name, "info"))
    if not model:
        return {"status": "unverified model"}
    bus = "0003" if model[1] == "usb" else "0005"
    if f"{bus}:{model[2].lower()}" not in record["detected"]:
        return {"status": "model mismatch"}

    profile = int(ratbag(name, "profile", "active", "get"))

    def read(*args):
        return ratbag(name, "profile", profile, *args, "get")

    current = {
        "profile": profile,
        "rate_hz": int(read("rate")),
        "dpi": int(read("dpi").removesuffix("dpi")),
        "dpi_steps": [
            int(read("resolution", i, "dpi").removesuffix("dpi"))
            for i in range(len(baseline["dpi_steps"]))
        ],
    }
    differences = [key for key in current if current[key] != baseline[key]]
    for index, action in enumerate(baseline["buttons"]):
        if action is None:
            continue
        # Never print a replacement action, which could contain a private macro.
        if read("button", index, "action") != f"Button: {index} is mapped to '{action}'":
            differences.append(f"button {index}")
    if int(ratbag(name, "profile", "active", "get")) != profile:
        return {"status": "profile changed during scan"}
    return {"status": "compared", "current": current, "differences": differences}


def main():
    records = inventory(Path("/sys/bus/hid/devices"))
    for key, record in records.items():
        baseline = ROOT / f"{key}.json"
        if record["detected"] and baseline.exists() and "ratbag" in record:
            try:
                record["comparison"] = compare_mouse(record, json.loads(baseline.read_text()))
            except (OSError, subprocess.SubprocessError, ValueError):
                record["comparison"] = {"status": "ratbagctl unavailable or unreadable"}
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
