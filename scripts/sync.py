#!/usr/bin/env python3
"""Sync Spotify playlist + SoundCloud Likes, then push both to MEGA via API."""
from __future__ import annotations

import argparse

from common import (
    SOUNDCLOUD_PROJECT,
    SOUNDCLOUD_PYTHON,
    SPOTIFY_PROJECT,
    SPOTIFY_PYTHON,
    UPLOAD_ROOTS,
    ensure_layout,
    run,
)
from mega_upload import forget_session, get_client, upload_tree
from repair import refresh_review, repair


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-only", action="store_true", help="skip the MEGA upload")
    parser.add_argument("--upload-only", action="store_true", help="skip both downloaders")
    parser.add_argument("--dry-run", action="store_true", help="print commands; no download or upload")
    parser.add_argument("--limit", type=int, help="only first N SoundCloud likes (default: all)")
    parser.add_argument("--sleep-requests", type=float, default=1.0)
    parser.add_argument("--fragments", type=int, default=2)
    parser.add_argument("--replace-changed", action="store_true", help="replace remote files whose size changed")
    parser.add_argument("--forget-session", action="store_true", help="clear cached MEGA session first")
    parser.add_argument("--no-repair", action="store_true", help="skip missing-file detection")
    args = parser.parse_args()

    ensure_layout()

    if args.forget_session:
        forget_session()

    spotify_repair_indices: list[int] = []
    if not args.upload_only:
        if args.no_repair:
            print("\n=== Repair: skipped (--no-repair) ===", flush=True)
        else:
            print("\n=== Repair: check disk vs playlist/likes ===", flush=True)
            spotify_repair_indices = repair(
                limit=args.limit if not args.dry_run else None,
                dry_run=args.dry_run,
            )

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

        print("\n=== SoundCloud Likes ===", flush=True)
        soundcloud_cmd = [SOUNDCLOUD_PYTHON, str(SOUNDCLOUD_PROJECT / "scripts/download_likes.py")]
        if args.limit:
            soundcloud_cmd += ["--limit", str(args.limit)]
        soundcloud_cmd += [
            "--sleep-requests", str(args.sleep_requests),
            "--fragments", str(args.fragments),
        ]
        run(soundcloud_cmd, cwd=SOUNDCLOUD_PROJECT, dry_run=args.dry_run)

    if not args.download_only:
        print("\n=== MEGA upload ===", flush=True)
        client = get_client(dry_run=args.dry_run)
        for local_root, remote_parts in UPLOAD_ROOTS:
            upload_tree(
                client,
                local_root,
                remote_parts,
                dry_run=args.dry_run,
                replace_changed=args.replace_changed,
            )

    print("\ndone", flush=True)


if __name__ == "__main__":
    main()
