"""Compare one playlist's archive against files on disk.

A row is missing when it is a real track with a YouTube id but its recorded
file no longer exists (or it failed). Also regenerates review.csv from the
current low-confidence matches.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playlists_config import resolve_audio_path  # noqa: E402

REVIEW_FIELDS = [
    "idx", "name", "artist", "yt_title", "score", "duration_diff",
    "needs_review", "file",
]


def spotify_missing(data: Path, music_dir: Path) -> list[int]:
    """Return indices of tracks that should exist on disk but do not."""
    status_path = data / "status.csv"
    matches_path = data / "matches.csv"
    if not status_path.exists() or not matches_path.exists():
        return []

    with matches_path.open(encoding="utf-8") as handle:
        matches = {row["idx"]: row for row in csv.DictReader(handle)}

    latest: dict[str, dict] = {}
    with status_path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            latest[row["idx"]] = row

    missing: set[int] = set()
    for idx, match in matches.items():
        if match.get("kind") != "track" or not match.get("name", "").strip():
            continue
        if not match.get("yt_id"):
            continue
        status = latest.get(idx)
        if (
            status
            and status.get("status") == "ok"
            and resolve_audio_path(status.get("file", ""), music_dir).exists()
        ):
            continue
        missing.add(int(idx))
    return sorted(missing)


def refresh_review(playlist: dict) -> int:
    """Regenerate review.csv from the current low-confidence matches."""
    data = playlist["data"]
    matches_path = data / "matches.csv"
    if not matches_path.exists():
        return 0
    statuses: dict[str, dict] = {}
    status_path = data / "status.csv"
    if status_path.exists():
        with status_path.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                statuses[row["idx"]] = row

    rows = []
    with matches_path.open(encoding="utf-8") as handle:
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
                    "file": str(resolve_audio_path(
                        statuses.get(match.get("idx", ""), {}).get("file", ""),
                        playlist["music"],
                    )),
                }
            )

    review_path = data / "review.csv"
    with review_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REVIEW_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(
        f"[review] {playlist['name']}: refreshed review.csv "
        f"({len(rows)} low-confidence match(es))",
        flush=True,
    )
    return len(rows)


def repair(playlist: dict, dry_run: bool = False) -> list[int]:
    """Report missing files for one playlist. Returns indices to re-download."""
    indices = spotify_missing(playlist["data"], playlist["music"])
    print(
        f"[repair] {playlist['name']}: {len(indices)} track(s) missing or failed on disk",
        flush=True,
    )
    return indices
