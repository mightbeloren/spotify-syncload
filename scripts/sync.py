#!/usr/bin/env python3
"""Sync the Spotify playlist archive from disk state and YouTube matches."""
from __future__ import annotations

import argparse

from common import SPOTIFY_PROJECT, SPOTIFY_PYTHON, ensure_layout, run
from repair import refresh_review, repair


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print commands; no download")
    parser.add_argument("--no-repair", action="store_true", help="skip missing-file detection")
    args = parser.parse_args()

    ensure_layout()

    spotify_repair_indices: list[int] = []
    if args.no_repair:
        print("\n=== Repair: skipped (--no-repair) ===", flush=True)
    else:
        print("\n=== Repair: check disk vs playlist ===", flush=True)
        spotify_repair_indices = repair(dry_run=args.dry_run)

    print("\n=== Spotify playlist ===", flush=True)
    spotify_cmd = [str(SPOTIFY_PYTHON), str(SPOTIFY_PROJECT / "scripts/sync.py")]
    run(spotify_cmd, cwd=SPOTIFY_PROJECT, dry_run=args.dry_run)

    if spotify_repair_indices and not args.dry_run:
        print(
            f"[repair] re-downloading {len(spotify_repair_indices)} missing Spotify track(s)",
            flush=True,
        )
        first, last = min(spotify_repair_indices), max(spotify_repair_indices)
        repair_cmd = [
            str(SPOTIFY_PYTHON), str(SPOTIFY_PROJECT / "scripts/download.py"),
            "--format", "m4a", "--workers", "4", "--fragments", "4",
            "--retry-failed", "--start", str(first), "--end", str(last),
        ]
        run(repair_cmd, cwd=SPOTIFY_PROJECT, dry_run=False)

    if args.dry_run:
        print("[review] dry-run: would refresh data/review.csv from matches.csv", flush=True)
    else:
        refresh_review()

    print("\ndone", flush=True)


if __name__ == "__main__":
    main()
