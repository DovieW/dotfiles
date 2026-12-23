"""Install the stable Rex CLI without interrupting running sessions."""

import os
import sys
import tempfile
from pathlib import Path

import core


def install(target, check_only):
    core.check(not target.is_symlink(), "Refusing to replace a Rex symlink")
    metadata = core.manifest()
    version = metadata["version"]
    if target.exists():
        current = core.probe.sem(core.probe.run(target, "version"))
        if core.key(current) >= core.key(version):
            print(f"Rex {current} already installed")
            return
    else:
        current = None
    if not check_only:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as directory:
            stage = Path(directory)
            core.rex_files(version, stage, metadata)
            if current:
                core.backup(target, "rex", current)
            os.replace(stage / "rex", target)
    print(f"CHANGED Rex {version}")


if __name__ == "__main__":
    core.check(sys.argv[1:] in (["--ensure"], ["--check"]), "Expected --ensure or --check")
    install(Path.home() / ".local/bin/rex", sys.argv[1] == "--check")
