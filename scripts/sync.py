#!/usr/bin/env python3
"""Sync every configured Spotify playlist, one playlist at a time."""
from __future__ import annotations

import argparse
import sys

from common import ROOT, SPOTIFY_PROJECT, SPOTIFY_PYTHON, run
from repair import refresh_review, repair

sys.path.insert(0, str(ROOT))

from playlists_config import ensure_dirs, select_playlists  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--playlist", help="sync only this playlist name or id")
    parser.add_argument(
        "--format", choices=["m4a", "mp3", "flac", "best"], default="m4a",
        help="audio format; m4a (default), mp3 320k, flac (largest), or best source",
    )
    parser.add_argument("--dry-run", action="store_true", help="print commands; no download")
    parser.add_argument("--no-repair", action="store_true", help="skip missing-file detection")
    args = parser.parse_args()

    playlists = select_playlists(args.playlist)
    if not playlists:
        raise SystemExit("no playlists configured; add one with scripts/playlists.py add <url>")

    for playlist in playlists:
        ensure_dirs(playlist)
        selector = playlist["id"]
        print(f"\n=== {playlist['name']} [{selector}] ===", flush=True)

        repair_indices: list[int] = []
        if args.no_repair:
            print("[repair] skipped (--no-repair)", flush=True)
        else:
            repair_indices = repair(playlist, dry_run=args.dry_run)

        spotify_cmd = [
            str(SPOTIFY_PYTHON), str(SPOTIFY_PROJECT / "scripts/sync.py"),
            "--playlist", selector, "--format", args.format,
        ]
        run(spotify_cmd, cwd=SPOTIFY_PROJECT, dry_run=args.dry_run)

        if repair_indices and not args.dry_run:
            print(
                f"[repair] re-downloading {len(repair_indices)} missing track(s)",
                flush=True,
            )
            first, last = min(repair_indices), max(repair_indices)
            repair_cmd = [
                str(SPOTIFY_PYTHON), str(SPOTIFY_PROJECT / "scripts/download.py"),
                "--playlist", selector,
                "--format", args.format, "--workers", "4", "--fragments", "4",
                "--retry-failed", "--start", str(first), "--end", str(last),
            ]
            run(repair_cmd, cwd=SPOTIFY_PROJECT, dry_run=False)

        if args.dry_run:
            print("[review] dry-run: would refresh review.csv from matches.csv", flush=True)
        else:
            refresh_review(playlist)

    print("\ndone", flush=True)


if __name__ == "__main__":
    main()
