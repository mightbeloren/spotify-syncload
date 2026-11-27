# Spotify playlist archive

This is the Spotify part of the single `cloud-sync` repository. It is not a
standalone project anymore; use the root venv at `../.venv`.

## Layout

- `scripts/` — `sync.py`, `fetch.py`, `match.py`, `download.py`, `common.py`
- `data/`
  - `wanted.csv` — playlist snapshot, keyed by Spotify URI
  - `matches.csv` — chosen YouTube ID and confidence score per item
  - `status.csv` — per-track result, used for resume
  - `report.csv` — final wanted-vs-got report
  - `review.csv` — low-confidence matches worth a listen
- `music/My playlist #1/` — finished M4A files
- `.cache/` — pip/yt-dlp/temp caches, redirected here by `common.py`
- `logs/` — match/download logs

All paths are anchored to this folder, even when scripts are launched from the
repo root.

## Update this playlist only

```bash
cd /home/loren/Work/cloud-sync
.venv/bin/python spotify/scripts/sync.py
```

It fetches the playlist, appends only new items, matches them on YouTube, and
downloads M4A with cover art and lyrics. Existing files are untouched; removed
songs are not deleted (the archive is additive).

## Manual commands

```bash
cd /home/loren/Work/cloud-sync

# Initial snapshot only — overwrites wanted.csv, do not use for updates
.venv/bin/python spotify/scripts/fetch.py

# Re-match all, or a range
.venv/bin/python spotify/scripts/match.py
.venv/bin/python spotify/scripts/match.py --start 352 --end 361
.venv/bin/python spotify/scripts/match.py --retry-missing
.venv/bin/python spotify/scripts/match.py --retry-review

# Download (direct M4A, no re-encode, parallel)
.venv/bin/python spotify/scripts/download.py --format m4a --workers 4 --fragments 4
.venv/bin/python spotify/scripts/download.py --format m4a --workers 4 --fragments 4 --retry-failed
.venv/bin/python spotify/scripts/download.py --format m4a --workers 4 --fragments 4 --start 352 --end 361
.venv/bin/python spotify/scripts/download.py --force
.venv/bin/python spotify/scripts/download.py --retag
```

## Notes

- Audio is YouTube AAC (~128 kbps) copied directly — no lossy re-encode.
- `needs_review` is set when score < 0.70 or duration difference > 10s; those
  matches are still downloaded. Check `data/review.csv`.
- The combined `scripts/sync.py` refreshs this review file automatically.
