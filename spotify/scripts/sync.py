"""Sync newly added tracks for one playlist into its own archive.

Appends new songs to wanted.csv, matches them on YouTube, and downloads them as
M4A into spotify/downloads/<playlist name>/. Existing files are left untouched.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys

from spotapi import PublicPlaylist

from common import get_playlist
from fetch import WANTED_FIELDS


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--playlist", help="playlist name or id from playlists.json")
    parser.add_argument(
        "--format", choices=["m4a", "mp3", "flac", "best"], default="m4a",
        help="audio format; m4a (default), mp3 320k, flac (largest), or best source",
    )
    args = parser.parse_args()

    playlist = get_playlist(args.playlist)
    selector = playlist["id"]
    data = playlist["data"]
    wanted_path = data / "wanted.csv"
    scripts = playlist["data"].parents[2] / "scripts"  # spotify/scripts
    common_args = ["--playlist", selector]

    if not wanted_path.exists() or wanted_path.stat().st_size == 0:
        print(f"[{playlist['name']}] wanted.csv missing; creating initial snapshot", flush=True)
        subprocess.run([sys.executable, str(scripts / "fetch.py"), *common_args], check=True)
        print(f"[{playlist['name']}] fresh start: matching and downloading all items", flush=True)
        subprocess.run([sys.executable, str(scripts / "match.py"), *common_args], check=True)
        subprocess.run(
            [
                sys.executable, str(scripts / "download.py"), *common_args,
                "--format", args.format, "--workers", "4", "--fragments", "4",
            ],
            check=True,
        )
        return

    old = list(csv.DictReader(wanted_path.open(encoding="utf-8")))
    known = {row["spotify_uri"] for row in old}
    fields = list(old[0].keys()) if old else WANTED_FIELDS

    api = PublicPlaylist(playlist["id"])
    info = api.get_playlist_info(limit=1)["data"]["playlistV2"]
    meta_path = data / "playlist_meta.json"
    meta = {
        "id": playlist["id"],
        "url": playlist["url"],
        "name": info.get("name", playlist["name"]),
        "description": info.get("description", ""),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    new = []
    for chunk in api.paginate_playlist():
        for item in chunk.get("items", []):
            item_data = (item.get("itemV2") or {}).get("data") or {}
            uri = item_data.get("uri", "")
            if not uri or uri in known:
                continue
            artists = [
                a.get("profile", {}).get("name", "")
                for a in (item_data.get("artists") or {}).get("items", [])
            ]
            album = item_data.get("albumOfTrack") or {}
            covers = (album.get("coverArt") or {}).get("sources") or []
            cover = (
                max(covers, key=lambda s: s.get("width") or 0).get("url", "")
                if covers else ""
            )
            new.append(
                {
                    "idx": str(len(old) + len(new) + 1),
                    "kind": (item_data.get("__typename") or "unknown").lower(),
                    "name": item_data.get("name", ""),
                    "artist": "; ".join(a for a in artists if a),
                    "album": album.get("name", ""),
                    "duration_ms": str(
                        (item_data.get("trackDuration") or {}).get("totalMilliseconds") or 0
                    ),
                    "spotify_uri": uri,
                    "cover_url": cover,
                    "playable": str(
                        (item_data.get("playability") or {}).get("playable", "")
                    ).lower(),
                }
            )

    if not new:
        print(f"[{playlist['name']}] no new songs in the playlist")
        return

    with wanted_path.open("a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=fields).writerows(new)

    print(f"[{playlist['name']}] added {len(new)} new item(s):")
    for row in new:
        print(f"  {row['idx']:>3}  {row['name']}")

    first, last = new[0]["idx"], new[-1]["idx"]
    subprocess.run(
        [sys.executable, str(scripts / "match.py"), *common_args,
         "--start", first, "--end", last],
        check=True,
    )
    subprocess.run(
        [
            sys.executable, str(scripts / "download.py"), *common_args,
            "--format", args.format, "--workers", "4", "--fragments", "4",
            "--start", first, "--end", last,
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
