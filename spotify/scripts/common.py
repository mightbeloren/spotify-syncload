"""Shared paths and helpers. Everything is anchored to this project folder."""
from __future__ import annotations

import os
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(REPO))

from playlists_config import ensure_dirs, select_playlists as _select  # noqa: E402

# Redirect every cache/config location we control into the project.
CACHE = ROOT / ".cache"
for key, value in {
    "XDG_CACHE_HOME": str(CACHE),
    "XDG_CONFIG_HOME": str(CACHE / "config"),
    "PIP_CACHE_DIR": str(CACHE / "pip"),
    "TMPDIR": str(CACHE / "tmp"),
}.items():
    os.environ[key] = value

LOGS = ROOT / "logs"
DOWNLOAD_TMP = CACHE / "dl"
YT_CACHE = CACHE / "yt-dlp"

for directory in (LOGS, DOWNLOAD_TMP, YT_CACHE, CACHE / "config", CACHE / "tmp"):
    directory.mkdir(parents=True, exist_ok=True)

_BAD_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def sanitize(value: str, limit: int = 120) -> str:
    value = unicodedata.normalize("NFC", value or "")
    value = _BAD_CHARS.sub("", value)
    value = re.sub(r"\s+", " ", value).strip(" .")
    return value[:limit]


def norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").lower()
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def similarity(a: str, b: str) -> float:
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def get_playlist(selector: str | None) -> dict:
    """Resolve one playlist from the root registry and ensure its folders exist."""
    matches = _select(selector)
    if not matches:
        raise ValueError("no playlists configured; add one with scripts/playlists.py add <url>")
    playlist = matches[0]
    ensure_dirs(playlist)
    return playlist


def all_playlists() -> list[dict]:
    playlists = _select(None)
    for playlist in playlists:
        ensure_dirs(playlist)
    return playlists
