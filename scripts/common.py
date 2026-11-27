"""Shared paths, symlink layout, and subprocess helpers."""
from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
DATA = ROOT / "data"
MUSIC = ROOT / "Music"

SPOTIFY_PROJECT = ROOT / "spotify"
SOUNDCLOUD_PROJECT = ROOT / "soundcloud"

SPOTIFY_PYTHON = str(ROOT / ".venv/bin/python")
SOUNDCLOUD_PYTHON = str(ROOT / ".venv/bin/python")

# (friendly path in this project, actual archive folder inside this repo)
MUSIC_LINKS = {
    MUSIC / "Spotify" / "My Playlist #1": SPOTIFY_PROJECT / "music" / "My playlist #1",
    MUSIC / "Soundcloud" / "Likes": SOUNDCLOUD_PROJECT / "music" / "Likes",
}

UPLOAD_ROOTS = [
    (MUSIC / "Spotify" / "My Playlist #1", ["Audio", "Spotify", "My Playlist #1"]),
    (MUSIC / "Soundcloud" / "Likes", ["Audio", "Soundcloud", "Likes"]),
]

for directory in (CACHE, DATA, MUSIC):
    directory.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("XDG_CACHE_HOME", str(CACHE))
os.environ.setdefault("TMPDIR", str(CACHE / "tmp"))
(CACHE / "tmp").mkdir(parents=True, exist_ok=True)


def ensure_layout() -> None:
    """Expose both archives under Music/ without copying any audio."""
    for link, target in MUSIC_LINKS.items():
        link.parent.mkdir(parents=True, exist_ok=True)
        relative_target = Path(os.path.relpath(target, link.parent))
        if link.is_symlink():
            if link.resolve() == target.resolve():
                continue
            print(f"[layout] repointing {link} -> {relative_target}")
            link.unlink()
            link.symlink_to(relative_target, target_is_directory=True)
            continue
        if link.exists():
            print(f"[layout] {link} already exists as a real folder; leaving it alone")
            continue
        link.symlink_to(relative_target, target_is_directory=True)
        print(f"[layout] linked {link} -> {relative_target}")


def run(cmd: list[str], cwd: Path | None = None, dry_run: bool = False, check: bool = True) -> int:
    shown = " ".join(shlex.quote(part) for part in cmd)
    prefix = f"cd {shlex.quote(str(cwd))} && " if cwd else ""
    print(f"+ {prefix}{shown}", flush=True)
    if dry_run:
        return 0
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=check)
    return result.returncode
