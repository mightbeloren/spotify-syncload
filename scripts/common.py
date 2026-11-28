"""Shared paths and subprocess helpers."""
from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"

SPOTIFY_PROJECT = ROOT / "spotify"
SPOTIFY_PYTHON = str(ROOT / ".venv/bin/python")

for directory in (CACHE,):
    directory.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("XDG_CACHE_HOME", str(CACHE))
os.environ.setdefault("TMPDIR", str(CACHE / "tmp"))
(CACHE / "tmp").mkdir(parents=True, exist_ok=True)


def run(cmd: list[str], cwd: Path | None = None, dry_run: bool = False, check: bool = True) -> int:
    shown = " ".join(shlex.quote(part) for part in cmd)
    prefix = f"cd {shlex.quote(str(cwd))} && " if cwd else ""
    print(f"+ {prefix}{shown}", flush=True)
    if dry_run:
        return 0
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=check)
    return result.returncode
