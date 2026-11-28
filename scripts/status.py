#!/usr/bin/env python3
"""Read-only status report for spotify-syncload.

Agent-friendly: `--json` prints one JSON object to stdout, exits 0 on success
and 1 with the error on stderr. Never starts a sync or download.

Usage:
    .venv/bin/python scripts/status.py
    .venv/bin/python scripts/status.py --json
    .venv/bin/python scripts/status.py --json --playlist <name-or-id>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from common import ROOT
from repair import spotify_missing

sys.path.insert(0, str(ROOT))

from playlists_config import select_playlists  # noqa: E402


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _playlist_report(playlist: dict) -> dict:
    data = playlist["data"]
    wanted = _rows(data / "wanted.csv")
    matches = _rows(data / "matches.csv")
    statuses = {row["idx"]: row for row in _rows(data / "status.csv")}
    missing = spotify_missing(data, playlist["music"])
    audio_files = (
        sum(1 for path in playlist["music"].iterdir() if path.is_file())
        if playlist["music"].exists() else 0
    )
    return {
        "name": playlist["name"],
        "id": playlist["id"],
        "data": str(data),
        "download_dir": str(playlist["music"]),
        "audio_files": audio_files,
        "wanted_items": len(wanted),
        "matches": len(matches),
        "matched_with_youtube": sum(1 for row in matches if row.get("yt_id")),
        "needs_review": sum(1 for row in matches if row.get("needs_review") == "True"),
        "status_ok": sum(1 for row in statuses.values() if row.get("status") == "ok"),
        "missing_or_failed_on_disk": len(missing),
        "missing_indices_sample": missing[:20],
        "review_csv_exists": (data / "review.csv").exists(),
    }


def _running_downloads() -> list[str]:
    found = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            args = [
                part.decode(errors="ignore")
                for part in (proc / "cmdline").read_bytes().split(b"\x00")
                if part
            ]
        except OSError:
            continue
        if not args or "python" not in Path(args[0]).name:
            continue
        if any(arg.endswith("spotify/scripts/download.py") for arg in args):
            found.append(" ".join(args))
    return found


def build_report(selector: str | None = None) -> dict:
    reports = [_playlist_report(p) for p in select_playlists(selector)]
    return {
        "project": str(ROOT),
        "python": sys.executable,
        "playlists": reports,
        "totals": {
            "playlists": len(reports),
            "audio_files": sum(r["audio_files"] for r in reports),
            "wanted_items": sum(r["wanted_items"] for r in reports),
        },
        "download_running": _running_downloads(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--playlist", help="report only this playlist name or id")
    args = parser.parse_args()

    try:
        report = build_report(args.playlist)
    except Exception as exc:
        print(f"status failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"project: {report['project']}")
        for playlist in report["playlists"]:
            print(f"\n{playlist['name']} [{playlist['id']}]")
            print(f"  wanted: {playlist['wanted_items']}")
            print(f"  matched: {playlist['matched_with_youtube']}")
            print(f"  status ok: {playlist['status_ok']}")
            print(f"  audio files: {playlist['audio_files']}")
            print(f"  missing: {playlist['missing_or_failed_on_disk']}")
            print(f"  needs review: {playlist['needs_review']}")
            print(f"  download dir: {playlist['download_dir']}")
        print(f"\ntotals: {report['totals']}")
        print(f"download_running: {report['download_running']}")


if __name__ == "__main__":
    main()
