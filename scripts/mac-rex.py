"""Save the two Kubuntu endpoints in the Mac user's existing Rex installation."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

CONFIG = Path(__file__).resolve().parents[1] / "config/rex/mac-hosts.json"


def missing_hosts(desired, rows):
    missing = {}
    for label, endpoint in desired.items():
        matches = [row["host"] for row in rows if row["host"]["label"] == label]
        if not matches:
            missing[label] = endpoint
        elif len(matches) != 1 or endpoint not in matches[0]["endpoints"]:
            raise SystemExit(f"Resolve conflicting Rex host {label} manually.")
    return missing


def sync(check):
    rex = shutil.which("rex") or str(Path.home() / ".local/bin/rex")
    desired = json.loads(CONFIG.read_text())

    def missing():
        flags = ["--autostart=false"] if check else []
        output = subprocess.check_output([rex, *flags, "hosts", "--json"])
        return missing_hosts(desired, json.loads(output)["hosts"])

    pending = missing()
    if pending and not check:
        for label, endpoint in pending.items():
            subprocess.run([rex, "hosts", "add", label, endpoint], check=True)
        pending = missing()
    if pending:
        raise SystemExit("Missing Rex hosts " + ", ".join(pending))
    print("Saved Rex hosts verified for " + ", ".join(desired))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    try:
        sync(parser.parse_args().check)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Could not configure Rex. {exc}") from exc
