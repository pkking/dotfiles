#!/usr/bin/env python3
"""Run ShellCheck over repository shell scripts, excluding chezmoi templates."""
from __future__ import annotations

from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_GLOBS = (
    "dotfiles/.chezmoiscripts/*.sh",
    "dotfiles/dot_bashrc.d/*.sh",
    "dotfiles/dot_config/mise/*.sh",
    "dotfiles/dot_config/plasma-workspace/**/*.sh",
    "dotfiles/dot_local/bin/*.sh",
    "scripts/*.sh",
)


def main() -> int:
    shellcheck = os.environ.get("SHELLCHECK") or shutil.which("shellcheck")
    if shellcheck is None:
        print("shellcheck: command not found", file=sys.stderr)
        return 127
    scripts = sorted({path for pattern in SCRIPT_GLOBS for path in ROOT.glob(pattern)
                      if path.is_file() and not path.name.endswith(".tmpl")})
    if not scripts:
        print("shellcheck: no repository shell scripts found", file=sys.stderr)
        return 1
    relative = [str(path.relative_to(ROOT)) for path in scripts]
    print(f"shellcheck: checking {len(relative)} shell scripts")
    return subprocess.run([shellcheck, "--shell=bash", *relative], cwd=ROOT, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
