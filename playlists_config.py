"""Playlist registry and per-playlist paths for spotify-syncload."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent
CONFIG_PATH = REPO / "playlists.json"
SPOTIFY_ROOT = REPO / "spotify"
DATA_ROOT = SPOTIFY_ROOT / "data" / "playlists"
def _downloads_root() -> Path:
    """Allow downloads to live outside the repo (e.g. the phone's Music folder)."""
    configured = os.environ.get("SPOTIFY_DOWNLOADS_DIR")
    path = Path(configured).expanduser() if configured else SPOTIFY_ROOT / "downloads"
    return path if path.is_absolute() else REPO / path


DOWNLOADS_ROOT = _downloads_root()

DEFAULT_PLAYLISTS = [
    {"name": "My playlist #1", "id": "5AsQMFMqRw5QCoRQgAEexY"},
]

_BAD_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def sanitize_name(value: str, limit: int = 120) -> str:
    """Make a playlist name safe for use as a folder name."""
    value = unicodedata.normalize("NFC", value or "")
    value = _BAD_CHARS.sub("", value)
    value = re.sub(r"\s+", " ", value).strip(" .")
    return value[:limit] or "playlist"


def parse_playlist_id(value: str) -> str:
    """Accept a Spotify playlist URL, URI, or bare id and return the id."""
    value = (value or "").strip()
    match = re.search(r"playlist[:/]([A-Za-z0-9_-]{10,})", value)
    if match:
        return match.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{10,}", value):
        return value
    raise ValueError(f"not a Spotify playlist URL/URI/id: {value!r}")


def load_entries() -> list[dict]:
    """Read the registry. A missing file falls back to the existing playlist."""
    if not CONFIG_PATH.exists():
        return [dict(entry) for entry in DEFAULT_PLAYLISTS]
    payload = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    entries = payload.get("playlists", [])
    if not isinstance(entries, list):
        raise ValueError("playlists.json: 'playlists' must be a list")
    result = []
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("id"):
            raise ValueError("playlists.json: each playlist needs an 'id'")
        result.append({"id": str(entry["id"]), "name": str(entry.get("name") or entry["id"])})
    return result


def save_entries(entries: list[dict]) -> None:
    CONFIG_PATH.write_text(
        json.dumps({"playlists": entries}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def as_playlists(entries: list[dict]) -> list[dict]:
    """Enrich registry entries with their state and download folders."""
    counts = Counter(sanitize_name(entry["name"]) for entry in entries)
    result = []
    for entry in entries:
        name = sanitize_name(entry["name"])
        if counts[name] > 1:
            name = f"{name} [{entry['id'][:8]}]"
        result.append(
            {
                "id": entry["id"],
                "name": entry["name"],
                "url": f"https://open.spotify.com/playlist/{entry['id']}",
                "data": DATA_ROOT / entry["id"],
                "music": DOWNLOADS_ROOT / name,
            }
        )
    return result


def select_playlists(selector: str | None = None) -> list[dict]:
    """Return all playlists, or the one matching a name/id selector."""
    playlists = as_playlists(load_entries())
    if not selector:
        return playlists
    needle = selector.strip().lower()
    matches = [
        p for p in playlists
        if needle == p["id"].lower() or needle == p["name"].lower()
    ]
    if not matches:
        raise ValueError(
            f"unknown playlist {selector!r}; configured: "
            + ", ".join(p["name"] for p in playlists)
        )
    return matches


def ensure_dirs(playlist: dict) -> None:
    playlist["data"].mkdir(parents=True, exist_ok=True)
    playlist["music"].mkdir(parents=True, exist_ok=True)


def resolve_audio_path(value: str, music_dir: Path) -> Path:
    """Resolve a saved file path after the repo or download root has moved.

    Accepts new-style filenames (relative to ``music_dir``) and legacy absolute
    paths, which are kept if they still exist.
    """
    if not value:
        return Path()
    path = Path(value).expanduser()
    if path.is_absolute() and path.exists():
        return path
    candidate = music_dir / path.name
    return candidate if candidate.exists() else path
