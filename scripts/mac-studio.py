"""Provision just the Mac studio launcher and isolated layout dependencies."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def provision(home, check):
    base = home / ".local/share/sticker-studio"
    source = ROOT / "config/mac-studio/Sticker Studio.command"
    launcher = base / source.name
    binary = home / ".local/bin"
    rex = Path("/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex")
    links = {binary / "sticker-studio": launcher, home / "Applications" / source.name: launcher}
    if not (binary / "rex").exists() and not shutil.which("rex"):
        if not rex.is_file():
            raise SystemExit("Install Rex.app in Applications first.")
        links[binary / "rex"] = rex
    if not shutil.which("codex"):
        raise SystemExit("Install Codex CLI first.")
    for link, target in links.items():
        if link.is_symlink() and link.readlink() == target:
            continue
        if link.exists() or link.is_symlink() or check:
            raise SystemExit(f"Missing or conflicting shortcut: {link}")
    if launcher.is_symlink():
        raise SystemExit(f"Expected a regular file at {launcher}")
    changed = not launcher.is_file() or launcher.read_bytes() != source.read_bytes()
    if check and (changed or not os.access(launcher, os.X_OK)):
        raise SystemExit("Run apply --profile mac-studio to refresh the launcher.")
    if not check:
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        if changed:
            with tempfile.NamedTemporaryFile(dir=base, delete=False) as f:
                f.write(source.read_bytes())
                os.fchmod(f.fileno(), 0o755)
            os.replace(f.name, launcher)
        elif not os.access(launcher, os.X_OK):
            launcher.chmod(0o755)
        for link, target in links.items():
            if not link.is_symlink():
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(target)
    python = base / "venv/bin/python"
    if not python.exists():
        if check:
            raise SystemExit("Missing studio virtual environment.")
        subprocess.run([sys.executable, "-m", "venv", str(base / "venv")], check=True)
    packages = json.loads((ROOT / "profiles/mac-studio.yml").read_text())["packages"]["pip"]
    probe = [str(python), "-c", "from importlib.metadata import version; import sys; "
             "sys.exit(any(version(p.split('==')[0]) != p.split('==')[1] for p in sys.argv[1:]))", *packages]
    if subprocess.run(probe, stderr=subprocess.DEVNULL).returncode:
        if check:
            raise SystemExit("Layout dependencies need an update.")
        subprocess.run([str(python), "-m", "pip", "install", "--only-binary=:all:", *packages], check=True)
        subprocess.run(probe, check=True)
    if not (base / "share-url").is_file():
        raise SystemExit(f"Save the private SMB URL in {base / 'share-url'} and mount it in Finder.")
    subprocess.run([str(launcher), "--check"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if platform.system() != "Darwin":
        parser.error("macOS required")
    os.environ["PATH"] = f"{Path.home()}/.local/bin:/opt/homebrew/bin:" + os.environ["PATH"]
    provision(Path.home(), args.check)
