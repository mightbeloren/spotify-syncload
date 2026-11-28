#!/usr/bin/env python3
"""Read-only status report for the cloud-sync project.

Agent-friendly: `--json` prints one JSON object to stdout, exits 0 on success
and 1 with the error on stderr. Never starts a sync or download.

Usage:
    .venv/bin/python scripts/status.py
    .venv/bin/python scripts/status.py --json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from common import MUSIC_LINKS, SPOTIFY_PROJECT
from repair import spotify_missing

SPOTIFY_DATA = SPOTIFY_PROJECT / "data"


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _layout() -> list[dict]:
    result = []
    for link, target in MUSIC_LINKS.items():
        result.append(
            {
                "link": str(link),
                "target": str(target),
                "is_symlink": link.is_symlink(),
                "resolves_to": str(link.resolve()) if link.exists() else None,
                "file_count": sum(1 for f in link.iterdir() if f.is_file()) if link.exists() else 0,
            }
        )
    return result


def _spotify() -> dict:
    wanted = _rows(SPOTIFY_DATA / "wanted.csv")
    matches = _rows(SPOTIFY_DATA / "matches.csv")
    statuses = _rows(SPOTIFY_DATA / "status.csv")
    missing = spotify_missing()
    return {
        "wanted_items": len(wanted),
        "matches": len(matches),
        "matched_with_youtube": sum(1 for row in matches if row.get("yt_id")),
        "needs_review": sum(1 for row in matches if row.get("needs_review") == "True"),
        "status_ok": sum(1 for row in statuses if row.get("status") == "ok"),
        "missing_or_failed_on_disk": len(missing),
        "missing_indices_sample": missing[:20],
        "review_csv_exists": (SPOTIFY_DATA / "review.csv").exists(),
    }


def _running_downloads() -> list[str]:
    found = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            cmdline = (proc / "cmdline").read_bytes().replace(b"\x00", b" ").decode(errors="ignore")
        except OSError:
            continue
        if "spotify/scripts/download.py" in cmdline:
            found.append(cmdline.strip())
    return found


def build_report() -> dict:
    return {
        "project": str(Path(__file__).resolve().parents[1]),
        "python": sys.executable,
        "layout": _layout(),
        "spotify": _spotify(),
        "download_running": _running_downloads(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args()

    try:
        report = build_report()
    except Exception as exc:
        print(f"status failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"project: {report['project']}")
        for item in report["layout"]:
            print(f"layout: {item['link']} -> {item['target']} ({item['file_count']} files)")
        print(f"spotify: {report['spotify']}")
        print(f"download_running: {report['download_running']}")


if __name__ == "__main__":
    main()
