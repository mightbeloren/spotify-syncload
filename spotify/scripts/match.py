"""Match each Spotify track to a YouTube candidate and score the match."""
from __future__ import annotations

import argparse
import csv
import time

import yt_dlp

from common import YT_CACHE, get_playlist, norm, similarity

BAD_MARKERS = (
    "slowed",
    "reverb",
    "sped up",
    "karaoke",
    "cover",
    "live at",
    "remix",
    "lyrics video",
)


def strip_artists(title: str, artists: list[str]) -> str:
    stripped = norm(title)
    for artist in artists:
        artist_norm = norm(artist)
        if artist_norm:
            stripped = stripped.replace(artist_norm, " ")
    return stripped.strip()


def score_candidate(name: str, artist: str, duration_s: float, candidate: dict) -> tuple[float, float]:
    title = candidate.get("title") or ""
    channel = candidate.get("channel") or ""
    first_artist = artist.split(";")[0] if artist else ""
    all_artists = [a for a in artist.split(";") if a]
    c_title = norm(title)
    c_channel = norm(channel)

    title_score = max(
        similarity(name, title),
        similarity(name, strip_artists(title, all_artists)),
        similarity(name, strip_artists(title, [first_artist])),
    )
    artist_score = max(
        similarity(first_artist, title),
        similarity(first_artist, channel),
        1.0 if norm(first_artist) and norm(first_artist) in c_title else 0.0,
        1.0 if norm(first_artist) and norm(first_artist) in c_channel else 0.0,
    )

    yt_duration = candidate.get("duration") or 0
    diff = abs(float(yt_duration or 0) - duration_s)
    duration_score = max(0.0, 1.0 - diff / 30.0)

    penalty = 0.12 if any(marker in c_title for marker in BAD_MARKERS) else 0.0
    score = 0.50 * title_score + 0.30 * artist_score + 0.20 * duration_score - penalty
    return max(0.0, score), diff


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--playlist", help="playlist name or id from playlists.json")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=10_000)
    parser.add_argument("--retry-review", action="store_true")
    parser.add_argument("--retry-missing", action="store_true")
    args = parser.parse_args()

    data = get_playlist(args.playlist)["data"]
    wanted = list(csv.DictReader((data / "wanted.csv").open(encoding="utf-8")))
    existing: dict[str, dict] = {}
    match_path = data / "matches.csv"
    if match_path.exists():
        for row in csv.DictReader(match_path.open(encoding="utf-8")):
            retry = (args.retry_review and row.get("needs_review") == "True") or (
                args.retry_missing and not row.get("yt_id")
            )
            if not retry:
                existing[int(row["idx"])] = row

    fields = [
        "idx", "kind", "name", "artist", "album", "duration_ms", "spotify_uri", "cover_url",
        "yt_id", "yt_title", "yt_channel", "yt_duration", "score", "duration_diff", "needs_review",
    ]
    opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreconfig": True,
        "extract_flat": "in_playlist",
        "playlistend": 6,
        "skip_download": True,
        "cachedir": str(YT_CACHE),
        "socket_timeout": 20,
        "retries": 2,
    }

    output = []
    for row in wanted:
        idx = int(row["idx"])
        if idx < args.start or idx > args.end:
            if idx in existing:
                output.append(existing[idx])
            continue
        if idx in existing:
            output.append(existing[idx])
            continue
        if row["kind"] != "track" or not row["name"].strip():
            result = dict(row)
            result.update(yt_id="", yt_title="", yt_channel="", yt_duration="", score="",
                          duration_diff="", needs_review="False")
            output.append(result)
            continue

        first_artist = row["artist"].split(";")[0]
        query = row["name"] if args.retry_missing else f"{first_artist} {row['name']}"
        candidates = []
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info("ytsearch5:" + query, download=False)
            candidates = [e for e in (info or {}).get("entries", []) if e]
        except Exception as exc:
            print(f"[{idx:03d}] search failed: {type(exc).__name__}: {exc}")

        spotify_s = int(row["duration_ms"] or 0) / 1000.0
        best, best_score, best_diff = None, -1.0, 999.0
        for candidate in candidates:
            score, diff = score_candidate(row["name"], row["artist"], spotify_s, candidate)
            if score > best_score:
                best, best_score, best_diff = candidate, score, diff

        result = dict(row)
        if best:
            result.update(
                yt_id=best.get("id", ""),
                yt_title=best.get("title", ""),
                yt_channel=best.get("channel", ""),
                yt_duration=best.get("duration", ""),
                score=f"{best_score:.3f}",
                duration_diff=f"{best_diff:.1f}",
                needs_review=str(best_score < 0.70 or best_diff > 10),
            )
        else:
            result.update(yt_id="", yt_title="", yt_channel="", yt_duration="",
                          score="", duration_diff="", needs_review="True")
        output.append(result)

        if idx % 25 == 0:
            print(f"[{idx:03d}] matched {len(output)} / {len(wanted)}", flush=True)
            with match_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(output)
        time.sleep(0.35)

    with match_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(output)

    matched = sum(1 for r in output if r.get("yt_id"))
    review = sum(1 for r in output if r.get("needs_review") == "True")
    print(f"saved {match_path}: {matched} matched, {review} flagged for review")


if __name__ == "__main__":
    main()
