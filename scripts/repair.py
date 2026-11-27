"""Compare playlist/likes against files on disk and un-archive missing tracks.

Spotify: reads status.csv + matches.csv; a row is missing when it is a real
track with a YouTube id but its recorded file no longer exists (or it failed).
SoundCloud: lists current Likes, checks for the expected numbered filename, and
removes missing tracks from yt-dlp's download archive so the next run refetches
them.
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path

from common import MUSIC, SOUNDCLOUD_PROJECT, SPOTIFY_PROJECT

SPOTIFY_STATUS = SPOTIFY_PROJECT / "data/status.csv"
SPOTIFY_MATCHES = SPOTIFY_PROJECT / "data/matches.csv"
SOUNDCLOUD_ARCHIVE = SOUNDCLOUD_PROJECT / "data/downloaded.txt"
SPOTIFY_REVIEW = SPOTIFY_PROJECT / "data/review.csv"
SPOTIFY_MUSIC = MUSIC / "Spotify" / "My Playlist #1"
SOUNDCLOUD_MUSIC = MUSIC / "Soundcloud" / "Likes"

REVIEW_FIELDS = [
    "idx", "name", "artist", "yt_title", "score", "duration_diff",
    "needs_review", "file",
]

NUMBERED = re.compile(r"^(\d{3}) - ")


def spotify_missing(status_path: Path = SPOTIFY_STATUS, matches_path: Path = SPOTIFY_MATCHES) -> list[int]:
    """Return indices of tracks that should exist on disk but do not."""
    if not status_path.exists() or not matches_path.exists():
        return []

    with matches_path.open(encoding="utf-8") as handle:
        matches = {row["idx"]: row for row in csv.DictReader(handle)}

    latest: dict[str, dict] = {}
    with status_path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            latest[row["idx"]] = row

    missing: set[int] = set()
    for idx, status in latest.items():
        match = matches.get(idx, {})
        if match.get("kind") != "track" or not match.get("name", "").strip():
            continue
        if not match.get("yt_id"):
            continue
        recorded = Path(status.get("file", ""))
        if status.get("status") == "ok" and recorded.exists():
            continue
        missing.add(int(idx))
    return sorted(missing)


def refresh_review() -> int:
    """Regenerate review.csv from the current low-confidence Spotify matches."""
    if not SPOTIFY_MATCHES.exists():
        return 0
    statuses: dict[str, dict] = {}
    if SPOTIFY_STATUS.exists():
        with SPOTIFY_STATUS.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                statuses[row["idx"]] = row

    rows = []
    with SPOTIFY_MATCHES.open(encoding="utf-8") as handle:
        for match in csv.DictReader(handle):
            if match.get("needs_review") != "True":
                continue
            rows.append(
                {
                    "idx": match.get("idx", ""),
                    "name": match.get("name", ""),
                    "artist": match.get("artist", ""),
                    "yt_title": match.get("yt_title", ""),
                    "score": match.get("score", ""),
                    "duration_diff": match.get("duration_diff", ""),
                    "needs_review": "True",
                    "file": statuses.get(match.get("idx", ""), {}).get("file", ""),
                }
            )

    with SPOTIFY_REVIEW.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REVIEW_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"[review] refreshed {SPOTIFY_REVIEW}: {len(rows)} low-confidence match(es)", flush=True)
    return len(rows)


def soundcloud_likes() -> list[tuple[str, str, str]]:
    """Return (id, title, url) for each individual liked track, in order."""
    sys.path.insert(0, str(SOUNDCLOUD_PROJECT / "scripts"))
    import download_likes as dl

    url = dl.resolve_you_url(dl.DEFAULT_URL)
    cmd = dl.ytdlp_base() + [
        "--cookies", str(dl.COOKIE_FILE),
        "--sleep-requests", "1",
        "--flat-playlist",
        "--print", "%(playlist_index)s\t%(id)s\t%(title)s\t%(url)s",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        raise RuntimeError("could not list SoundCloud Likes")

    entries: list[tuple[str, str, str]] = []
    for line in result.stdout.splitlines():
        parts = line.split("\t", 3)
        if len(parts) != 4:
            continue
        _index, track_id, title, track_url = parts
        if not track_id or "/sets/" in track_url:
            continue
        entries.append((track_id, title, track_url))
    return entries


def soundcloud_missing(
    entries: list[tuple[str, str, str]],
    music_dir: Path = SOUNDCLOUD_MUSIC,
) -> list[tuple[str, str, str]]:
    """Return liked tracks with no matching numbered file in music_dir."""
    prefixes = set()
    if music_dir.exists():
        for path in music_dir.iterdir():
            if path.is_file() and NUMBERED.match(path.name):
                prefixes.add(path.name[:6])
    return [
        entry
        for number, entry in enumerate(entries, 1)
        if f"{number:03d} - " not in prefixes
    ]


def unarchive_soundcloud(
    missing: list[tuple[str, str, str]],
    archive_path: Path = SOUNDCLOUD_ARCHIVE,
) -> int:
    """Remove missing track ids from yt-dlp's download archive."""
    lines = archive_path.read_text(encoding="utf-8").splitlines() if archive_path.exists() else []
    unwanted = {f"soundcloud {track_id}" for track_id, _title, _url in missing}
    kept = [line for line in lines if line.strip() and line.strip() not in unwanted]
    removed = len(lines) - len(kept)
    archive_path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
    return removed


def repair(limit: int | None = None, dry_run: bool = False) -> list[int]:
    """Repair missing files. Returns Spotify indices that need re-downloading."""
    spotify_indices = spotify_missing()
    print(
        f"[repair] Spotify: {len(spotify_indices)} track(s) missing or failed on disk",
        flush=True,
    )

    if dry_run:
        print("[repair] dry-run: would list SoundCloud Likes and check numbered files")
        return spotify_indices

    entries = soundcloud_likes()
    if limit:
        entries = entries[:limit]
    missing = soundcloud_missing(entries)
    print(
        f"[repair] SoundCloud: {len(entries)} liked tracks, {len(missing)} missing on disk",
        flush=True,
    )
    for track_id, title, url in missing[:10]:
        print(f"[repair]   {title} ({url})", flush=True)
    if len(missing) > 10:
        print(f"[repair]   ... and {len(missing) - 10} more", flush=True)
    if missing:
        removed = unarchive_soundcloud(missing)
        print(f"[repair] removed {removed} SoundCloud id(s) from the download archive", flush=True)
    return spotify_indices
