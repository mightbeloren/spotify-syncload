"""Fetch the public playlist metadata into data/wanted.csv (no auth needed)."""
from __future__ import annotations

import csv
import json

from spotapi import PublicPlaylist

from common import DATA, PLAYLIST_ID, PLAYLIST_URL


def main() -> None:
    api = PublicPlaylist(PLAYLIST_ID)
    info = api.get_playlist_info(limit=1)["data"]["playlistV2"]
    meta = {
        "id": PLAYLIST_ID,
        "url": PLAYLIST_URL,
        "name": info.get("name", "Spotify playlist"),
        "description": info.get("description", ""),
    }
    (DATA / "playlist_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    chunks = list(api.paginate_playlist())
    (DATA / "playlist.json").write_text(json.dumps(chunks, indent=2), encoding="utf-8")

    rows = []
    for chunk in chunks:
        for item in chunk.get("items", []):
            data = (item.get("itemV2") or {}).get("data") or {}
            kind = (data.get("__typename") or "unknown").lower()
            name = data.get("name") or ""
            artists = [
                a.get("profile", {}).get("name", "")
                for a in (data.get("artists") or {}).get("items", [])
            ]
            artist = "; ".join(a for a in artists if a)
            album_data = data.get("albumOfTrack") or {}
            album = album_data.get("name", "")
            covers = (album_data.get("coverArt") or {}).get("sources") or []
            if not covers:
                covers = (data.get("coverArt") or {}).get("sources") or []
            cover = ""
            if covers:
                cover = max(covers, key=lambda s: s.get("width") or 0).get("url", "")

            duration_ms = (
                (data.get("trackDuration") or {}).get("totalMilliseconds")
                or (data.get("episodeDuration") or {}).get("totalMilliseconds")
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
                    "spotify_uri": data.get("uri", ""),
                    "cover_url": cover,
                    "playable": str((data.get("playability") or {}).get("playable", "")).lower(),
                }
            )

    fields = list(rows[0].keys())
    with (DATA / "wanted.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"playlist: {meta['name']}")
    print(f"items: {len(rows)}")
    for kind in sorted({r["kind"] for r in rows}):
        print(f"  {kind}: {sum(r['kind'] == kind for r in rows)}")


if __name__ == "__main__":
    main()
