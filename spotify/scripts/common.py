"""Shared paths and helpers. Everything is anchored to this project folder."""
from __future__ import annotations

import os
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Redirect every cache/config location we control into the project.
CACHE = ROOT / ".cache"
for key, value in {
    "XDG_CACHE_HOME": str(CACHE),
    "XDG_CONFIG_HOME": str(CACHE / "config"),
    "PIP_CACHE_DIR": str(CACHE / "pip"),
    "TMPDIR": str(CACHE / "tmp"),
}.items():
    os.environ[key] = value

DATA = ROOT / "data"
MUSIC = ROOT / "music"
LOGS = ROOT / "logs"
DOWNLOAD_TMP = CACHE / "dl"
YT_CACHE = CACHE / "yt-dlp"

for directory in (DATA, MUSIC, LOGS, DOWNLOAD_TMP, YT_CACHE, CACHE / "config", CACHE / "tmp"):
    directory.mkdir(parents=True, exist_ok=True)

PLAYLIST_ID = "5AsQMFMqRw5QCoRQgAEexY"
PLAYLIST_URL = f"https://open.spotify.com/playlist/{PLAYLIST_ID}"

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
