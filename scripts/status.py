#!/usr/bin/env python3
"""Read-only status report for the cloud-sync project.

Agent-friendly: `--json` prints one JSON object to stdout, exits 0 on success
and 1 with the error on stderr. Never logs in interactively or starts a sync.

Usage:
    .venv/bin/python scripts/status.py
    .venv/bin/python scripts/status.py --json
    .venv/bin/python scripts/status.py --json --mega
    .venv/bin/python scripts/status.py --json --live
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from common import (
    MUSIC,
    MUSIC_LINKS,
    SOUNDCLOUD_PROJECT,
    SPOTIFY_PROJECT,
    UPLOAD_ROOTS,
)
from mega_upload import ENV_PATH, SESSION_PATH
from repair import SOUNDCLOUD_ARCHIVE, SOUNDCLOUD_MUSIC, spotify_missing, soundcloud_likes, soundcloud_missing

SPOTIFY_DATA = SPOTIFY_PROJECT / "data"


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _count_file(path: Path) -> int:
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip()) if path.exists() else 0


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


def _soundcloud(live: bool) -> dict:
    likes_path = SOUNDCLOUD_PROJECT / "data" / "likes-tracks.txt"
    if live:
        urls = [entry[2] for entry in soundcloud_likes()]
        source = "live"
    else:
        urls = (
            [line.strip() for line in likes_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            if likes_path.exists() else []
        )
        source = "local likes-tracks.txt"
    entries = [(str(i), url, url) for i, url in enumerate(urls, 1)]
    missing = soundcloud_missing(entries)
    cookie_path = SOUNDCLOUD_PROJECT / "cookies" / "soundcloud.txt"
    return {
        "liked_tracks": len(urls),
        "list_source": source,
        "download_archive_entries": _count_file(SOUNDCLOUD_ARCHIVE),
        "files_on_disk": sum(1 for f in SOUNDCLOUD_MUSIC.iterdir() if f.is_file()) if SOUNDCLOUD_MUSIC.exists() else 0,
        "missing_on_disk": len(missing),
        "missing_sample": [url for _id, _title, url in missing[:10]],
        "cookies_exist": cookie_path.exists(),
    }


def _mega(enabled: bool) -> dict:
    result = {
        "session_file_exists": SESSION_PATH.exists(),
        "env_file_exists": ENV_PATH.exists(),
        "checked": enabled,
        "folders": [],
    }
    if not enabled:
        result["note"] = "pass --mega to count remote files using the cached session"
        return result

    from mega import Mega

    from mega_upload import _cached_client, _files_at, _folder_handle

    client = _cached_client(forget_bad=False)
    if client is None:
        result["error"] = "no usable cached session; run sync once interactively or set MEGA_EMAIL/MEGA_PASSWORD"
        return result

    files = client.get_files()
    for local_root, parts in UPLOAD_ROOTS:
        parent = client.root_id
        for part in parts:
            parent = _folder_handle(files, parent, part, {})
            if parent is None:
                break
        folder = {
            "remote_path": "/" + "/".join(parts),
            "local_path": str(local_root),
            "exists_remote": parent is not None,
            "files": 0,
            "bytes": 0,
        }
        if parent is not None:
            seen = set()
            queue = [parent]
            while queue:
                current = queue.pop()
                if current in seen:
                    continue
                seen.add(current)
                for node in files.values():
                    if node.get("p") != current:
                        continue
                    if node.get("t") == 0:
                        folder["files"] += 1
                        folder["bytes"] += int(node.get("s") or 0)
                    elif node.get("t") == 1:
                        queue.append(node["h"])
        result["folders"].append(folder)
    return result


def _running_downloads() -> list[str]:
    found = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            cmdline = (proc / "cmdline").read_bytes().replace(b"\x00", b" ").decode(errors="ignore")
        except OSError:
            continue
        if "download_likes.py" in cmdline or "/usr/bin/yt-dlp" in cmdline:
            found.append(cmdline.strip())
    return found


def build_report(live: bool = False, mega: bool = False) -> dict:
    return {
        "project": str(Path(__file__).resolve().parents[1]),
        "python": sys.executable,
        "siblings": {
            "spotify_archive_exists": SPOTIFY_PROJECT.exists(),
            "soundcloud_archive_exists": SOUNDCLOUD_PROJECT.exists(),
            "spotify_venv_exists": (SPOTIFY_PROJECT / ".venv/bin/python").exists(),
        },
        "layout": _layout(),
        "spotify": _spotify(),
        "soundcloud": _soundcloud(live),
        "mega": _mega(mega),
        "download_running": _running_downloads(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--mega", action="store_true", help="count remote MEGA files (cached session only)")
    parser.add_argument("--live", action="store_true", help="fetch current SoundCloud Likes over the network")
    args = parser.parse_args()

    try:
        report = build_report(live=args.live, mega=args.mega)
    except Exception as exc:
        print(f"status failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"project: {report['project']}")
        print(f"siblings: {report['siblings']}")
        for item in report["layout"]:
            print(f"layout: {item['link']} -> {item['target']} ({item['file_count']} files)")
        print(f"spotify: {report['spotify']}")
        print(f"soundcloud: {report['soundcloud']}")
        print(f"mega: {report['mega']}")
        print(f"download_running: {report['download_running']}")


if __name__ == "__main__":
    main()
