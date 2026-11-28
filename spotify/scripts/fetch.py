"""Fetch a playlist into its own data folder (no Spotify auth needed)."""
from __future__ import annotations

import argparse
import csv
import json

from spotapi import PublicPlaylist

from common import get_playlist

WANTED_FIELDS = [
    "idx", "kind", "name", "artist", "album", "duration_ms",
    "spotify_uri", "cover_url", "playable",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--playlist", help="playlist name or id from playlists.json")
    args = parser.parse_args()

    playlist = get_playlist(args.playlist)
    data = playlist["data"]
    api = PublicPlaylist(playlist["id"])
    info = api.get_playlist_info(limit=1)["data"]["playlistV2"]
    meta = {
        "id": playlist["id"],
        "url": playlist["url"],
        "name": info.get("name", playlist["name"]),
        "description": info.get("description", ""),
    }
    (data / "playlist_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    chunks = list(api.paginate_playlist())
    (data / "playlist.json").write_text(json.dumps(chunks, indent=2), encoding="utf-8")

    rows = []
    for chunk in chunks:
        for item in chunk.get("items", []):
            data_item = (item.get("itemV2") or {}).get("data") or {}
            kind = (data_item.get("__typename") or "unknown").lower()
            name = data_item.get("name") or ""
            artists = [
                a.get("profile", {}).get("name", "")
                for a in (data_item.get("artists") or {}).get("items", [])
            ]
            artist = "; ".join(a for a in artists if a)
            album_data = data_item.get("albumOfTrack") or {}
            album = album_data.get("name", "")
            covers = (album_data.get("coverArt") or {}).get("sources") or []
            if not covers:
                covers = (data_item.get("coverArt") or {}).get("sources") or []
            cover = ""
            if covers:
                cover = max(covers, key=lambda s: s.get("width") or 0).get("url", "")

            duration_ms = (
                (data_item.get("trackDuration") or {}).get("totalMilliseconds")
                or (data_item.get("episodeDuration") or {}).get("totalMilliseconds")
                or 0
            )
            rows.append(
                {
                    "idx": len(rows) + 1,
                    "kind": kind,
                    "name": name,
                    "artist": artist,
                    "album": album,
                    "duration_ms": duration_ms,
                    "spotify_uri": data_item.get("uri", ""),
                    "cover_url": cover,
                    "playable": str(
                        (data_item.get("playability") or {}).get("playable", "")
                    ).lower(),
                }
            )

    fields = WANTED_FIELDS
    with (data / "wanted.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"playlist: {meta['name']}")
    print(f"items: {len(rows)}")
    for kind in sorted({r["kind"] for r in rows}):
        print(f"  {kind}: {sum(r['kind'] == kind for r in rows)}")


if __name__ == "__main__":
    main()
