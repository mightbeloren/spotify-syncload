# AGENTS.md — spotify-syncload

## What this project is

`spotify-syncload` syncs Spotify playlists to local audio. It reads each
playlist from `playlists.json`, finds YouTube candidates with confidence
scoring, and downloads M4A with thumbnail and lyrics into
`spotify/downloads/<playlist name>/` by default. `SPOTIFY_DOWNLOADS_DIR` can
redirect downloads elsewhere (e.g. the phone's Music folder in Termux). There is
no cloud upload.

```text
spotify-syncload/
├── playlists.json
├── scripts/
├── spotify/{scripts,data/playlists/<id>,downloads/<name>}
├── .venv/
└── .cache/
```

## Golden rules

1. A status request is **read-only**. Do not start a sync unless the user
   explicitly asks to sync/run/repair/download.
2. Do not use `--no-repair` unless the user asks for it.
3. Low-confidence Spotify matches are intentionally kept and downloaded. Do not
   discard them or re-match unless asked.
4. `--delete-files` on `playlists.py remove` deletes local state and audio.
   Use it only when explicitly requested.
5. Never print or commit credential files. This project has none.

## Environment

| Variable | Purpose |
| --- | --- |
| `SPOTIFY_DOWNLOADS_DIR` | Download root; defaults to `spotify/downloads` in the repo. |
| `FFMPEG_BIN` | Override ffmpeg discovery (otherwise `ffmpeg` from `PATH`). |

Saved file paths are resolved against the current download folder, so moving
the repo or download root does not lose track of audio already on disk.

## Agent entry points

Commands assume the project root:

```bash
cd /home/loren/Work/spotify-syncload
```

### Status (safe, run first)

```bash
.venv/bin/python scripts/status.py --json
.venv/bin/python scripts/status.py --json --playlist <name-or-id>
```

Key fields:

| Field | Meaning |
| --- | --- |
| `download_running` | If non-empty, do not sync. |
| `playlists[].wanted_items` / `status_ok` | Playlist size vs downloaded count. |
| `playlists[].audio_files` | Files in that playlist's download folder. |
| `playlists[].missing_or_failed_on_disk` | Tracks repair will re-download. |
| `playlists[].needs_review` | Low-confidence matches; see that playlist's `review.csv`. |
| `totals` | Counts across all playlists. |

### Preview

```bash
.venv/bin/python scripts/sync.py --dry-run
.venv/bin/python scripts/sync.py --dry-run --playlist <name-or-id>
```

No download. Report the commands and counts.

### Full sync (all playlists)

```bash
.venv/bin/python scripts/sync.py
```

Per playlist it:

1. Re-downloads missing files via saved YouTube IDs.
2. Fetches new playlist items and matches them.
3. Downloads into `spotify/downloads/<playlist name>/`.
4. Refreshes that playlist's `review.csv`.

Variants:

```bash
.venv/bin/python scripts/sync.py --playlist <name-or-id>
.venv/bin/python scripts/sync.py --format flac   # or mp3 / best
.venv/bin/python scripts/sync.py --no-repair     # only on explicit request
```

`--format` choices: `m4a` (default), `mp3` (320k), `flac` (largest files),
`best` (original YouTube stream, no embedded tags). YouTube has no true FLAC
source; `flac` is a transcode of the best available lossy stream. Changing
format does not convert files already on disk.

### Playlist management

```bash
.venv/bin/python scripts/playlists.py list
.venv/bin/python scripts/playlists.py add <spotify-url-or-id> [name]
.venv/bin/python scripts/playlists.py remove <name-or-id> [--delete-files]
```

`remove` only edits `playlists.json` unless `--delete-files` is given.

### Direct sub-project commands

Each accepts `--playlist <name-or-id>`:

```bash
.venv/bin/python spotify/scripts/sync.py --playlist <name>
.venv/bin/python spotify/scripts/fetch.py --playlist <name>
.venv/bin/python spotify/scripts/match.py --playlist <name> --retry-review
.venv/bin/python spotify/scripts/match.py --playlist <name> --retry-missing
.venv/bin/python spotify/scripts/download.py --playlist <name> --format m4a --workers 4 --fragments 4
```

## Fresh clone setup

System tools: `curl` and `ffmpeg`.

```bash
cd ~/Work/spotify-syncload
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" \
  .venv/bin/python -m pip install \
    spotapi==1.2.8 yt-dlp==2026.11.23 yt-dlp-ejs==0.8.0 \
    mutagen==1.48.1 requests==2.34.2 pymongo redis websockets
```

A fresh clone has `playlists.json` but no audio. The first real sync downloads
all matched tracks.

## Termux (Android)

The whole workflow runs on the phone. Install tools and grant storage access:

```bash
pkg update && pkg install python ffmpeg curl nodejs
termux-setup-storage
mkdir -p ~/storage/music/spotify-syncload
```

Clone the repo, create the venv, install the same Python packages as above, then
add this to `~/.bashrc` so downloads land in the phone's Music folder:

```bash
export SPOTIFY_DOWNLOADS_DIR="$HOME/storage/music/spotify-syncload"
```

Run `termux-wake-lock` before a sync and `termux-wake-unlock` after. The first
sync on a fresh clone re-downloads the archive once into that folder because the
tracked state keeps the YouTube IDs but not the audio. Prefer M4A over FLAC on a
phone.

## Reporting format

```text
Spotify: <audio>/<wanted> files per playlist, N missing, N low-confidence matches
Action taken: none / dry-run / full sync
```

If `download_running` is non-empty, say so first.

## Related files

- `README.md` — human-facing commands and behavior.
- `playlists_config.py` — registry parsing and per-playlist paths.
- `scripts/status.py` — read-only report with `--json`.
- `scripts/sync.py` — the combined workflow entry point.
- `scripts/playlists.py` — add/remove/list playlists.
- `scripts/repair.py` — missing-file detection and review refresh.
- `spotify/README.md` — downloader details.
- `.opencode/skills/spotify-syncload/SKILL.md` — OpenCode skill.
- `/home/loren/Work/opencode.json` — registers the skill under `~/Work`.
