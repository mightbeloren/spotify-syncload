# Spotify downloader

The Spotify half of `spotify-syncload`. Use the root venv at `../.venv`.

## Layout

- `scripts/` — `sync.py`, `fetch.py`, `match.py`, `download.py`, `common.py`
- `data/playlists/<playlist id>/`
  - `wanted.csv` — playlist snapshot, keyed by Spotify URI
  - `matches.csv` — chosen YouTube ID and confidence score per item
  - `status.csv` — per-track result, used for resume
  - `report.csv` — final wanted-vs-got report
  - `review.csv` — low-confidence matches worth a listen
  - `playlist_meta.json`, `playlist.json` — metadata and raw API dump
- `downloads/<playlist name>/` — finished M4A files
- `.cache/` — pip/yt-dlp/temp caches
- `logs/` — match/download logs

Every script takes `--playlist <name-or-id>` to select a playlist from the root
`playlists.json`. Paths are anchored to this folder regardless of launch dir.

## Update one playlist

```bash
cd /home/loren/Work/spotify-syncload
.venv/bin/python spotify/scripts/sync.py --playlist "My playlist #1"
```

It fetches the playlist, appends only new items, matches them on YouTube, and
downloads M4A with cover art and lyrics. Existing files are untouched; removed
songs are not deleted (the archive is additive).

## Manual commands

```bash
cd /home/loren/Work/spotify-syncload

# Initial snapshot only — overwrites wanted.csv, do not use for updates
.venv/bin/python spotify/scripts/fetch.py --playlist "My playlist #1"

# Re-match all, or a range
.venv/bin/python spotify/scripts/match.py --playlist "My playlist #1"
.venv/bin/python spotify/scripts/match.py --playlist "My playlist #1" --start 352 --end 361
.venv/bin/python spotify/scripts/match.py --playlist "My playlist #1" --retry-missing
.venv/bin/python spotify/scripts/match.py --playlist "My playlist #1" --retry-review

# Download (parallel). Formats: m4a (default), mp3, flac, best
.venv/bin/python spotify/scripts/download.py --playlist "My playlist #1" --format m4a --workers 4 --fragments 4
.venv/bin/python spotify/scripts/download.py --playlist "My playlist #1" --format flac --workers 4 --fragments 4
.venv/bin/python spotify/scripts/download.py --playlist "My playlist #1" --format m4a --retry-failed
.venv/bin/python spotify/scripts/download.py --playlist "My playlist #1" --force
.venv/bin/python spotify/scripts/download.py --playlist "My playlist #1" --retag
```

## Notes

- `m4a` copies the best AAC source directly; `mp3` and `flac` transcode from
  the best available source. `best` keeps the original stream (usually Opus
  in `.webm`) but cannot carry embedded cover/lyrics tags.
- FLAC maximizes file size but YouTube has no true lossless source.
- `needs_review` is set when score < 0.70 or duration difference > 10s; those
  matches are still downloaded. Check that playlist's `review.csv`.
- The combined `scripts/sync.py` refreshes every playlist's review file.
