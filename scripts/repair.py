"""Compare the Spotify playlist against files on disk.

A row is missing when it is a real track with a YouTube id but its recorded
file no longer exists (or it failed). Also regenerates review.csv from the
current low-confidence matches.
"""
from __future__ import annotations

import csv
from pathlib import Path

from common import SPOTIFY_PROJECT

SPOTIFY_STATUS = SPOTIFY_PROJECT / "data/status.csv"
SPOTIFY_MATCHES = SPOTIFY_PROJECT / "data/matches.csv"
SPOTIFY_REVIEW = SPOTIFY_PROJECT / "data/review.csv"

REVIEW_FIELDS = [
    "idx", "name", "artist", "yt_title", "score", "duration_diff",
    "needs_review", "file",
]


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


def repair(dry_run: bool = False) -> list[int]:
    """Report missing Spotify files. Returns indices that need re-downloading."""
    spotify_indices = spotify_missing()
    print(
        f"[repair] Spotify: {len(spotify_indices)} track(s) missing or failed on disk",
        flush=True,
    )
    return spotify_indices
