#!/usr/bin/env python3
"""Download individual tracks from your SoundCloud Likes.

SoundCloud Likes include liked playlists/sets as well as tracks. This script
lists the Likes, keeps only single-track entries, and downloads those — it
never follows a liked playlist.
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
COOKIE_FILE = ROOT / "cookies" / "soundcloud.txt"
DATA = ROOT / "data"
MUSIC = ROOT / "music"
TRACK_LIST = DATA / "likes-tracks.txt"
DEFAULT_URL = "https://soundcloud.com/you/likes"

for key, value in {
    "XDG_CACHE_HOME": str(CACHE),
    "TMPDIR": str(CACHE / "tmp"),
}.items():
    os.environ[key] = value
for directory in (CACHE / "tmp", CACHE / "yt-dlp", COOKIE_FILE.parent, DATA, MUSIC):
    directory.mkdir(parents=True, exist_ok=True)


def ytdlp_base() -> list[str]:
    venv_binary = Path(sys.executable).parent / "yt-dlp"
    binary = str(venv_binary) if venv_binary.exists() else (shutil.which("yt-dlp") or "/usr/bin/yt-dlp")
    return [binary, "--ignore-config", "--cache-dir", str(CACHE / "yt-dlp")]


def show(cmd: list[str]) -> None:
    print("+ " + " ".join(shlex.quote(part) for part in cmd), flush=True)


def detect_browser() -> str:
    home = Path.home()
    if (home / ".mozilla/firefox").exists() or (home / ".config/mozilla/firefox").exists():
        return "firefox"
    if (home / ".config/google-chrome").exists():
        return "chrome"
    if (home / ".config/chromium").exists():
        return "chromium"
    return "firefox"


def ensure_cookies(browser: str, url: str, refresh: bool, dry_run: bool) -> None:
    if COOKIE_FILE.exists() and not refresh:
        return
    cmd = ytdlp_base() + [
        "--cookies-from-browser", browser,
        "--cookies", str(COOKIE_FILE),
        "--flat-playlist",
        "--skip-download",
        url,
    ]
    if dry_run:
        show(cmd)
        return
    print(f"Exporting cookies from {browser} to {COOKIE_FILE} ...", flush=True)
    subprocess.run(cmd, check=True)


def resolve_you_url(url: str) -> str:
    """Turn soundcloud.com/you/likes into the real /<permalink>/likes URL."""
    if "soundcloud.com/you" not in url or not COOKIE_FILE.exists():
        return url
    try:
        result = subprocess.run(
            ["curl", "-sS", "-L", "-b", str(COOKIE_FILE), url],
            capture_output=True, text=True, timeout=30, check=True,
        )
        html = result.stdout
        user_marker = html.find('"urn":"soundcloud:users:')
        perms = [
            (m.start(), m.group(1))
            for m in re.finditer(r'"permalink":"([^"]+)"', html)
            if user_marker < 0 or m.start() < user_marker
        ]
        if perms:
            resolved = f"https://soundcloud.com/{perms[-1][1]}/likes"
            print(f"resolved {url} -> {resolved}", flush=True)
            return resolved
    except Exception as exc:
        print(f"could not resolve /you shortcut: {exc}", flush=True)
    return url


def list_likes(url: str, dry_run: bool) -> list[tuple[str, str, str, str]]:
    """Return (index, ie_key, title, url) for every entry in Likes."""
    cmd = ytdlp_base() + [
        "--cookies", str(COOKIE_FILE),
        "--sleep-requests", "1",
        "--flat-playlist",
        "--print", "%(playlist_index)s\t%(ie_key)s\t%(title)s\t%(url)s",
        url,
    ]
    if dry_run:
        show(cmd)
        return []
    show(cmd)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        sys.exit(result.returncode)
    entries = []
    for line in result.stdout.splitlines():
        parts = line.split("\t", 3)
        if len(parts) == 4:
            entries.append(tuple(parts))
    return entries


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--browser", default=None, help="browser to read cookies from (auto-detected by default)")
    parser.add_argument("--refresh-cookies", action="store_true")
    parser.add_argument("--format", default="bestaudio/best")
    parser.add_argument("--fragments", type=int, default=2)
    parser.add_argument("--sleep-requests", type=float, default=1.0,
                        help="seconds between requests (default 1, raise if rate-limited)")
    parser.add_argument("--limit", type=int, help="only download the first N liked tracks")
    parser.add_argument("--flat-playlist", action="store_true", help="list Likes entries, no download")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    args.browser = args.browser or detect_browser()

    ensure_cookies(args.browser, args.url, args.refresh_cookies, args.dry_run)
    url = resolve_you_url(args.url)
    entries = list_likes(url, args.dry_run)

    tracks = [e for e in entries if e[1] == "Soundcloud" and "/sets/" not in e[3]]
    skipped = [e for e in entries if e not in tracks]
    print(f"Likes: {len(entries)} items = {len(tracks)} tracks, {len(skipped)} playlists/other", flush=True)
    for entry in skipped:
        print(f"  skipping playlist: {entry[2]} ({entry[3]})", flush=True)

    if args.flat_playlist:
        for entry in entries:
            print(f"{entry[0]}\t{entry[1]}\t{entry[2]}\t{entry[3]}")
        return

    urls = [e[3] for e in tracks]
    if args.limit:
        urls = urls[:args.limit]
    TRACK_LIST.write_text("\n".join(urls) + ("\n" if urls else ""), encoding="utf-8")
    print(f"wrote {len(urls)} track URLs to {TRACK_LIST}", flush=True)

    cmd = ytdlp_base() + [
        "--cookies", str(COOKIE_FILE),
        "--no-playlist",
        "--batch-file", str(TRACK_LIST),
        "--format", args.format,
        "--concurrent-fragments", str(args.fragments),
        "--sleep-requests", str(args.sleep_requests),
        "--sleep-interval", "1",
        "--max-sleep-interval", "5",
        "--retries", "3",
        "--fragment-retries", "3",
        "--download-archive", str(DATA / "downloaded.txt"),
        "--no-overwrites",
        "--continue",
        "--add-metadata",
        "--embed-thumbnail",
        "--output",
        str(MUSIC / "Likes" / "%(autonumber)03d - %(uploader)s - %(title)s.%(ext)s"),
    ]
    if args.dry_run:
        show(cmd)
        return
    show(cmd)
    sys.exit(subprocess.run(cmd).returncode)


if __name__ == "__main__":
    main()
