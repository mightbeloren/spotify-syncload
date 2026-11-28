"""Download matched tracks with yt-dlp, embed cover + lyrics, and report results.

Default mode mirrors ytdlnis: bestaudio M4A copied directly (no re-encode),
with parallel fragment downloads and parallel workers.
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote

import requests
import yt_dlp
from mutagen.mp4 import MP4, MP4Cover
from mutagen.id3 import APIC, ID3, TALB, TIT2, TPE1, TRCK, USLT
from mutagen.mp3 import MP3
from mutagen.flac import FLAC, Picture

from common import DOWNLOAD_TMP, YT_CACHE, get_playlist, sanitize
from playlists_config import resolve_audio_path

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg")


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def append_status(row: dict, data: Path) -> None:
    path = data / "status.csv"
    exists = path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["idx", "name", "status", "file", "error"])
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def get_lyrics(name: str, artist: str, album: str, duration_ms: int) -> str:
    """Find lyrics, trying every credited artist and cleaned-up title variants."""
    artists = [part.strip() for part in artist.split(";") if part.strip()] or [""]
    titles = [name.strip()]
    base = re.sub(
        r"\s*[-\[(]\s*(?:super\s+|very\s+)?"
        r"(?:slowed|sped\s*up|reverb|remix|edit|version|mix).*$",
        "", name, flags=re.IGNORECASE,
    ).strip()
    if base and base not in titles:
        titles.append(base)
    shortened = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
    if shortened and shortened not in titles:
        titles.append(shortened)

    for title in titles:
        for person in artists:
            try:
                params = {"track_name": title, "artist_name": person}
                if album and title == name:
                    params["album_name"] = album
                if duration_ms and title == name:
                    params["duration"] = round(duration_ms / 1000)
                response = requests.get(
                    "https://api.lrclib.net/api/get", params=params, timeout=5
                )
                if response.ok:
                    lyrics = (response.json().get("plainLyrics") or "").strip()
                    if lyrics:
                        return lyrics
            except Exception:
                pass
        try:
            url = (
                "https://api.lyrics.ovh/v1/"
                + quote(artists[0], safe="")
                + "/"
                + quote(title, safe="")
            )
            response = requests.get(url, timeout=10)
            if response.ok:
                lyrics = (response.json().get("lyrics") or "").strip()
                if lyrics and not lyrics.lower().startswith("instrumental"):
                    return lyrics
        except Exception:
            pass
    return ""


def get_cover(url: str) -> tuple[bytes, str]:
    try:
        response = requests.get(url, timeout=20)
        if response.ok:
            return response.content, response.headers.get("content-type", "image/jpeg")
    except Exception:
        pass
    return b"", "image/jpeg"


def tag_file(path: Path, row: dict, fmt: str) -> tuple[bool, bool]:
    cover, mime = get_cover(row.get("cover_url", ""))
    has_cover = bool(cover)
    lyrics = get_lyrics(
        row["name"], row["artist"], row.get("album", ""), int(row.get("duration_ms") or 0)
    )
    has_lyrics = bool(lyrics)

    if fmt == "m4a":
        audio = MP4(path)
        if audio.tags is None:
            audio.add_tags()
        tags = audio.tags
        tags["©nam"] = [row["name"]]
        tags["©ART"] = [row["artist"]]
        if row.get("album"):
            tags["©alb"] = [row["album"]]
        tags["trkn"] = [(int(row["idx"]), 0)]
        if has_cover:
            image_format = (
                MP4Cover.FORMAT_PNG if "png" in mime else MP4Cover.FORMAT_JPEG
            )
            tags["covr"] = [MP4Cover(cover, imageformat=image_format)]
        if has_lyrics:
            tags["©lyr"] = lyrics
        audio.save()
    elif fmt == "mp3":
        audio = MP3(path, ID3=ID3)
        if audio.tags is None:
            audio.add_tags()
        tags = audio.tags
        for frame in ("TIT2", "TPE1", "TALB", "TRCK"):
            tags.delall(frame)
        tags.add(TIT2(encoding=3, text=row["name"]))
        tags.add(TPE1(encoding=3, text=row["artist"]))
        if row.get("album"):
            tags.add(TALB(encoding=3, text=row["album"]))
        tags.add(TRCK(encoding=3, text=row["idx"]))
        if has_cover:
            tags.delall("APIC")
            tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=cover))
        if has_lyrics:
            tags.delall("USLT")
            tags.add(USLT(encoding=3, lang="eng", desc="", text=lyrics))
        audio.save(v2_version=3)
    elif fmt == "flac":
        audio = FLAC(path)
        audio["TITLE"] = [row["name"]]
        audio["ARTIST"] = [row["artist"]]
        if row.get("album"):
            audio["ALBUM"] = [row["album"]]
        audio["TRACKNUMBER"] = [row["idx"]]
        if has_cover:
            picture = Picture()
            picture.type = 3
            picture.mime = mime
            picture.desc = "Cover"
            picture.data = cover
            audio.clear_pictures()
            audio.add_picture(picture)
        if has_lyrics:
            audio["LYRICS"] = lyrics
        audio.save()
    else:
        # Opus/WebM from the "best" format has no reliable mutagen tag support.
        return False, False

    return has_cover, has_lyrics


def download_one(row: dict, opts: dict, fmt: str, music_dir: Path) -> dict:
    idx = int(row["idx"])
    for stale in DOWNLOAD_TMP.glob(f"{idx}.*"):
        stale.unlink()

    status = {"idx": row["idx"], "name": row["name"], "status": "failed", "file": "", "error": ""}
    try:
        local_opts = dict(opts)
        local_opts["outtmpl"] = str(DOWNLOAD_TMP / f"{idx}.%(ext)s")
        with yt_dlp.YoutubeDL(local_opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={row['yt_id']}"])
        if fmt == "best":
            candidates = [
                path for path in DOWNLOAD_TMP.glob(f"{idx}.*")
                if path.is_file() and path.suffix not in {".part", ".ytdl", ".temp"}
            ]
            if not candidates:
                raise RuntimeError("yt-dlp produced no audio file")
            audio_file = candidates[0]
            ext = audio_file.suffix.lstrip(".")
        else:
            audio_file = DOWNLOAD_TMP / f"{idx}.{fmt}"
            if not audio_file.exists():
                raise RuntimeError(f"yt-dlp produced no {fmt} file")
            ext = fmt

        out_name = (
            f"{idx:03d} - {sanitize(row['artist'].split(';')[0])} - "
            f"{sanitize(row['name'])}.{ext}"
        )
        destination = music_dir / out_name
        has_cover, has_lyrics = tag_file(audio_file, row, ext)
        shutil.move(str(audio_file), str(destination))
        status.update(
            status="ok",
            file=destination.name,
            error=f"cover={int(has_cover)} lyrics={int(has_lyrics)}",
        )
    except Exception as exc:
        status["error"] = f"{type(exc).__name__}: {str(exc)[:180]}"
    return status


def write_report(
    matches: list[dict], statuses: dict[str, dict], data: Path, music_dir: Path
) -> None:
    fields = [
        "idx", "kind", "name", "artist", "status", "yt_title", "score",
        "needs_review", "file", "cover", "lyrics", "error",
    ]
    report = []
    for row in matches:
        status = statuses.get(row["idx"], {})
        detail = status.get("error", "") if status.get("status") == "ok" else ""
        cover = "1" if "cover=1" in detail else ("0" if detail else "")
        lyrics = "1" if "lyrics=1" in detail else ("0" if detail else "")
        report.append(
            {
                "idx": row["idx"],
                "kind": row.get("kind", ""),
                "name": row.get("name", ""),
                "artist": row.get("artist", ""),
                "status": status.get("status", "pending"),
                "yt_title": row.get("yt_title", ""),
                "score": row.get("score", ""),
                "needs_review": row.get("needs_review", ""),
                "file": str(resolve_audio_path(status.get("file", ""), music_dir)),
                "cover": cover,
                "lyrics": lyrics,
                "error": "" if detail else status.get("error", ""),
            }
        )
    path = data / "report.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(report)

    counts: dict[str, int] = {}
    for row in report:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(f"report: {path}")
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")
    ok = [r for r in report if r["status"] == "ok"]
    print(f"  cover embedded: {sum(r['cover'] == '1' for r in ok)}/{len(ok)}")
    print(f"  lyrics embedded: {sum(r['lyrics'] == '1' for r in ok)}/{len(ok)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--playlist", help="playlist name or id from playlists.json")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=10_000)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--force", action="store_true", help="re-download even if already ok")
    parser.add_argument("--retag", action="store_true")
    parser.add_argument("--no-download", action="store_true")
    parser.add_argument(
        "--format", choices=["m4a", "mp3", "flac", "best"], default="m4a",
        help="audio format; m4a (default), mp3 320k, flac (largest), or best source",
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--fragments", type=int, default=4)
    args = parser.parse_args()

    playlist = get_playlist(args.playlist)
    data = playlist["data"]
    music_dir = playlist["music"]
    music_dir.mkdir(parents=True, exist_ok=True)

    matches = read_csv(data / "matches.csv")
    statuses = {s["idx"]: s for s in read_csv(data / "status.csv")}

    opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreconfig": True,
        "noplaylist": True,
        "cachedir": str(YT_CACHE),
        "socket_timeout": 30,
        "retries": 3,
        "concurrent_fragments": args.fragments,
    }
    if FFMPEG:
        opts["ffmpeg_location"] = FFMPEG
    if args.format == "m4a":
        opts["format"] = "bestaudio[ext=m4a]"
    elif args.format == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"}
        ]
    elif args.format == "flac":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "flac"}
        ]
    else:
        opts["format"] = "bestaudio/best"

    pending = []
    for row in matches:
        idx = int(row["idx"])
        if idx < args.start or idx > args.end:
            continue
        if row["kind"] != "track" or not row["name"].strip():
            if row["idx"] not in statuses:
                status = {
                    "idx": row["idx"], "name": row["name"],
                    "status": "skipped-unavailable", "file": "", "error": "",
                }
                append_status(status, data)
                statuses[row["idx"]] = status
            continue
        previous = statuses.get(row["idx"])
        saved_file = (
            resolve_audio_path(previous.get("file", ""), music_dir)
            if previous else Path()
        )
        if (
            previous
            and previous.get("status") == "ok"
            and saved_file.exists()
            and not args.force
        ):
            if args.retag:
                path = saved_file
                try:
                    has_cover, has_lyrics = tag_file(path, row, path.suffix.lstrip("."))
                    print(f"[{idx:03d}] retag cover={has_cover} lyrics={has_lyrics}", flush=True)
                except Exception as exc:
                    print(f"[{idx:03d}] retag failed: {exc}", flush=True)
            continue
        if previous and not (args.retry_failed or args.force):
            continue
        if not row.get("yt_id"):
            status = {
                "idx": row["idx"], "name": row["name"],
                "status": "no-match", "file": "", "error": "",
            }
            append_status(status, data)
            statuses[row["idx"]] = status
            continue
        if not args.no_download:
            pending.append(row)

    if pending:
        print(f"downloading {len(pending)} tracks with {args.workers} workers", flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(download_one, row, opts, args.format, music_dir): row
                for row in pending
            }
            for future in as_completed(futures):
                row = futures[future]
                try:
                    status = future.result()
                except Exception as exc:
                    status = {
                        "idx": row["idx"], "name": row["name"], "status": "failed",
                        "file": "", "error": f"{type(exc).__name__}: {exc}",
                    }
                append_status(status, data)
                statuses[row["idx"]] = status
                mark = "ok  " if status["status"] == "ok" else "FAIL"
                print(f"[{row['idx']:>3}] {mark} {status['error'][:90]}", flush=True)

    write_report(matches, statuses, data, music_dir)


if __name__ == "__main__":
    main()
