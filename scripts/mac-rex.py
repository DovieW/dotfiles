"""Install Rex on macOS and save the two Kubuntu endpoints."""
import argparse
import hashlib
import os
import json
from pathlib import Path
import plistlib
import runpy
import subprocess
import tempfile
import uuid

CONFIG = Path(__file__).resolve().parents[1] / "config/rex/mac-hosts.json"


DMG = "https://blob.superlogical.com/public/rex-app/stable/Rex-1.0.1-2429.dmg"
SHA256 = "e565863659465119fcdc2e21950b0a252445d8897adab23e090ad527d1c80ca3"
CLI = "Contents/Helpers/Rex Server.rex/Contents/MacOS/rex"
SIGNER = ('anchor apple generic and identifier "com.superlogical.rex" '
          'and certificate leaf[subject.OU] = "AG92C3PT77"')


def verify(app):
    subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict",
                    "-R=" + SIGNER, app], check=True)
    if not os.access(app / CLI, os.X_OK):
        raise SystemExit(f"Missing Rex CLI in {app}")


def install(app):
    app.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir=app.parent) as stage:
        image = Path(tmp) / "Rex.dmg"
        mount = Path(tmp) / "volume"
        subprocess.run(["/usr/bin/curl", "-fsSL", "--proto", "=https", "--retry", "2",
                        "-o", image, DMG], check=True)
        if hashlib.sha256(image.read_bytes()).hexdigest() != SHA256:
            raise SystemExit("Rex disk image checksum mismatch.")
        subprocess.run(["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse",
                        "-noautoopen", "-mountpoint", mount, image], check=True)
        try:
            staged = Path(stage) / "Rex.app"
            subprocess.run(["/usr/bin/ditto", mount / "Rex.app", staged], check=True)
            verify(staged)
            if os.path.lexists(app):
                raise SystemExit(f"Refusing to replace {app}")
            staged.rename(app)
        finally:
            subprocess.run(["/usr/bin/hdiutil", "detach", mount], check=True)


def ensure_rex(check):
    system = Path("/Applications/Rex.app")
    local = Path.home() / "Applications/Rex.app"
    app = next((p for p in (system, local) if os.path.lexists(p)), None)
    link = Path.home() / ".local/bin/rex"
    if app is None:
        if check:
            raise SystemExit("Rex.app is missing. Apply the mac-rex profile.")
        app = system if os.access(system.parent, os.W_OK) else local
        install(app)
    else:
        verify(app)
    cli = app / CLI
    if not os.path.lexists(link):
        if check:
            raise SystemExit(f"Missing Rex CLI link at {link}")
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(cli)
    elif link.resolve() != cli.resolve():
        raise SystemExit(f"Resolve the existing CLI at {link} manually.")
    return str(cli)


def missing_hosts(desired, rows):
    missing = {}
    for label, endpoint in desired.items():
        matches = [row["host"] for row in rows if row["host"]["label"] == label]
        if not matches:
            missing[label] = endpoint
        elif len(matches) != 1 or endpoint not in matches[0]["endpoints"]:
            raise SystemExit(f"Resolve conflicting Rex host {label} manually.")
    return missing


DOMAIN = "com.superlogical.rex"
KEY = "RexSync.servers"


def directory():
    result = subprocess.run(["/usr/bin/defaults", "export", DOMAIN, "-"], capture_output=True)
    if result.returncode:
        domains = subprocess.check_output(["/usr/bin/defaults", "domains"], text=True)
        if DOMAIN in domains:
            raise SystemExit("Unable to read Rex preferences.")
        prefs = {}
    else:
        prefs = plistlib.loads(result.stdout)
    doc = json.loads(prefs[KEY]) if KEY in prefs else {"formatVersion": 1, "records": []}
    if doc.get("formatVersion") != 1 or not isinstance(doc.get("records"), list):
        raise SystemExit("Unsupported Rex app directory format.")
    return doc


def missing_app(desired, doc):
    pending = {}
    for label, endpoint in desired.items():
        matches = [r for r in doc["records"] if r["name"] == label or endpoint in r["locators"]]
        if not matches:
            pending[label] = endpoint
        elif (len(matches) != 1 or matches[0]["name"] != label
              or endpoint not in matches[0]["locators"]):
            raise SystemExit(f"Conflicting Rex.app host {label}.")
    return pending


def save_app(doc, pending, rows):
    # Use the server UUID so the app can mirror the same entry back to the CLI.
    records = list(doc["records"])
    ids = {uuid.UUID(r["id"]) for r in records}
    for label, endpoint in pending.items():
        host = next(r["host"] for r in rows if r["host"]["label"] == label)
        ident = uuid.UUID(host["id"].split(":")[-1])
        if ident in ids:
            raise SystemExit(f"Duplicate Rex.app identifier for {label}.")
        ids.add(ident)
        records.append({"id": str(ident).upper(), "name": label, "locators": [endpoint]})
    if directory() != doc:
        raise SystemExit("Rex preferences changed during apply. Retry.")
    data = json.dumps({**doc, "records": records}).encode().hex()
    subprocess.run(["/usr/bin/defaults", "write", DOMAIN, KEY, "-data", data], check=True)


def desired_hosts():
    try:
        peers = runpy.run_path(str(Path(__file__).with_name("workstation-endpoints.py")))["endpoints"]()
        return {label: "ssh://{user}@{host}".format(**peers[alias])
                for label, alias in json.loads(CONFIG.read_text()).items()}
    except (KeyError, ValueError) as exc:
        raise SystemExit("Configure desktop and laptop in homelab or private dotfiles/endpoints.json first.") from exc


def sync(check):
    desired = desired_hosts()
    rex = ensure_rex(check)
    doc = directory()
    pending = missing_app(desired, doc)
    if pending:
        if check:
            raise SystemExit("Missing Rex.app hosts " + ", ".join(pending))
        if subprocess.run(["/usr/bin/pgrep", "-x", "Rex"], stdout=subprocess.DEVNULL).returncode != 1:
            raise SystemExit("Quit Rex.app before applying missing hosts. Leave the server running.")

    def hosts():
        flags = ["--autostart=false"] if check else []
        output = subprocess.check_output([rex, *flags, "hosts", "--json"])
        return json.loads(output)["hosts"]

    rows = hosts()
    missing = missing_hosts(desired, rows)
    if missing and not check:
        for label, endpoint in missing.items():
            subprocess.run([rex, "hosts", "add", label, endpoint], check=True)
        rows = hosts()
        missing = missing_hosts(desired, rows)
    if missing:
        raise SystemExit("Missing Rex CLI hosts " + ", ".join(missing))
    if pending:
        save_app(doc, pending, rows)
        if missing_app(desired, directory()):
            raise SystemExit("Rex.app did not retain the saved hosts.")
    print("Verified Rex.app and CLI hosts for " + ", ".join(desired))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    try:
        sync(parser.parse_args().check)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Could not configure Rex. {exc}") from exc
