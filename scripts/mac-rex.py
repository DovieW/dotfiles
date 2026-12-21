"""Install Rex on macOS and save the two Kubuntu endpoints."""
import argparse
import hashlib
import os
import json
from pathlib import Path
import tempfile
import subprocess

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


def sync(check):
    rex = ensure_rex(check)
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
