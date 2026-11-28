"""Sync newly added playlist tracks into the archive.

Appends new songs to wanted.csv, matches them on YouTube, and downloads them as
M4A. Existing files are left untouched.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys

from spotapi import PublicPlaylist

from common import DATA, PLAYLIST_ID, ROOT


def main() -> None:
    wanted_path = DATA / "wanted.csv"
    scripts = ROOT / "scripts"
    if not wanted_path.exists() or wanted_path.stat().st_size == 0:
        print("wanted.csv missing; creating initial playlist snapshot", flush=True)
        subprocess.run([sys.executable, str(scripts / "fetch.py")], check=True)
        print("fresh start: matching and downloading all playlist items", flush=True)
        subprocess.run([sys.executable, str(scripts / "match.py")], check=True)
        subprocess.run(
            [
                sys.executable, str(scripts / "download.py"),
                "--format", "m4a", "--workers", "4", "--fragments", "4",
            ],
            check=True,
        )
        return
    old = list(csv.DictReader(wanted_path.open(encoding="utf-8")))
    known = {row["spotify_uri"] for row in old}
    fields = list(old[0].keys())

    api = PublicPlaylist(PLAYLIST_ID)
    info = api.get_playlist_info(limit=1)["data"]["playlistV2"]
    meta_path = DATA / "playlist_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["name"] = info.get("name", meta["name"])
    meta["description"] = info.get("description", "")
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    new = []
    for chunk in api.paginate_playlist():
        for item in chunk.get("items", []):
            data = (item.get("itemV2") or {}).get("data") or {}
            uri = data.get("uri", "")
            if not uri or uri in known:
                continue
            artists = [
                a.get("profile", {}).get("name", "")
                for a in (data.get("artists") or {}).get("items", [])
            ]
            album = data.get("albumOfTrack") or {}
            covers = (album.get("coverArt") or {}).get("sources") or []
            cover = (
                max(covers, key=lambda s: s.get("width") or 0).get("url", "")
                if covers else ""
            )
            new.append(
                {
                    "idx": str(len(old) + len(new) + 1),
                    "kind": (data.get("__typename") or "unknown").lower(),
                    "name": data.get("name", ""),
                    "artist": "; ".join(a for a in artists if a),
                    "album": album.get("name", ""),
                    "duration_ms": str(
                        (data.get("trackDuration") or {}).get("totalMilliseconds") or 0
                    ),
                    "spotify_uri": uri,
                    "cover_url": cover,
                    "playable": str(
                        (data.get("playability") or {}).get("playable", "")
                    ).lower(),
                }
            )

    if not new:
        print("no new songs in the playlist")
        return

    with wanted_path.open("a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=fields).writerows(new)

    print(f"added {len(new)} new item(s):")
    for row in new:
        print(f"  {row['idx']:>3}  {row['name']}")

    first, last = new[0]["idx"], new[-1]["idx"]
    scripts = ROOT / "scripts"
    subprocess.run(
        [sys.executable, str(scripts / "match.py"), "--start", first, "--end", last],
        check=True,
    )
    subprocess.run(
        [
            sys.executable, str(scripts / "download.py"),
            "--format", "m4a", "--workers", "4", "--fragments", "4",
            "--start", first, "--end", last,
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
