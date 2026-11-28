#!/usr/bin/env python3
"""Manage the playlists tracked by spotify-syncload.

Usage:
    .venv/bin/python scripts/playlists.py list
    .venv/bin/python scripts/playlists.py add <spotify-url-or-id> [name]
    .venv/bin/python scripts/playlists.py remove <name-or-id> [--delete-files]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from playlists_config import (  # noqa: E402
    as_playlists,
    load_entries,
    parse_playlist_id,
    save_entries,
)


def fetch_name(playlist_id: str) -> str:
    try:
        from spotapi import PublicPlaylist

        info = PublicPlaylist(playlist_id).get_playlist_info(limit=1)["data"]["playlistV2"]
        return info.get("name") or playlist_id
    except Exception as exc:
        print(f"[playlists] could not fetch playlist name ({exc}); using the id", flush=True)
        return playlist_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="show configured playlists")

    add = sub.add_parser("add", help="add a playlist by URL or id")
    add.add_argument("playlist")
    add.add_argument("name", nargs="?", default="")

    remove = sub.add_parser("remove", help="stop tracking a playlist")
    remove.add_argument("playlist")
    remove.add_argument(
        "--delete-files", action="store_true",
        help="also delete its state folder and downloaded audio",
    )

    args = parser.parse_args()
    entries = load_entries()

    if args.command == "list":
        playlists = as_playlists(entries)
        if not playlists:
            print("no playlists configured")
            return
        for playlist in playlists:
            print(f"{playlist['name']}  [{playlist['id']}]")
            print(f"  state: {playlist['data']}")
            print(f"  audio: {playlist['music']}")
        return

    if args.command == "add":
        playlist_id = parse_playlist_id(args.playlist)
        if any(entry["id"] == playlist_id for entry in entries):
            print(f"[playlists] already tracked: {playlist_id}")
            return
        name = args.name.strip() or fetch_name(playlist_id)
        entries.append({"name": name, "id": playlist_id})
        save_entries(entries)
        print(f"[playlists] added {name} [{playlist_id}]")
        return

    if args.command == "remove":
        needle = args.playlist.strip().lower()
        matches = [
            entry for entry in entries
            if needle == entry["id"].lower() or needle == entry["name"].lower()
        ]
        if not matches:
            raise SystemExit(f"unknown playlist {args.playlist!r}")
        entry = matches[0]
        entries.remove(entry)
        save_entries(entries)
        print(f"[playlists] removed {entry['name']} [{entry['id']}] from config")
        if args.delete_files:
            for playlist in as_playlists([entry]):
                for folder in (playlist["data"], playlist["music"]):
                    if folder.exists():
                        import shutil

                        shutil.rmtree(folder)
                        print(f"[playlists] deleted {folder}")
        else:
            print("[playlists] kept local state and audio; use --delete-files to remove them")


if __name__ == "__main__":
    main()
