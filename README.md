# spotify-syncload

Sync Spotify playlists, find matching audio on YouTube, and download it locally
with embedded thumbnail and lyrics. No cloud upload.

## Layout

```text
spotify-syncload/
├── playlists.json              registry of playlists to sync
├── scripts/                    sync, status, repair, playlist CLI
│   ├── sync.py
│   ├── status.py
│   ├── playlists.py
│   ├── repair.py
│   └── common.py
├── spotify/                    downloader and per-playlist state
│   ├── scripts/
│   ├── data/playlists/<id>/    wanted/matches/status/report/review CSVs
│   └── downloads/<name>/       finished audio for that playlist
└── .venv/                      one venv for all Python work
```

Audio lives in `spotify/downloads/<playlist name>/` by default. Set
`SPOTIFY_DOWNLOADS_DIR` to put it somewhere else (for example the phone's Music
folder in Termux). Each playlist has its own state folder keyed by Spotify
playlist ID, so removing or renaming a playlist never mixes its files with
another. Saved file paths are resolved against the current download folder, so
moving the repo or download root does not lose track of existing audio.

## One-time setup

```bash
cd /home/loren/Work/spotify-syncload
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" \
  .venv/bin/python -m pip install \
    spotapi==1.2.8 \
    yt-dlp==2026.11.23 \
    yt-dlp-ejs==0.8.0 \
    mutagen==1.48.1 \
    requests==2.34.2 \
    pymongo redis websockets
```

System tools: `curl` and `ffmpeg`.

## Manage playlists

```bash
.venv/bin/python scripts/playlists.py list
.venv/bin/python scripts/playlists.py add <spotify-url-or-id> [name]
.venv/bin/python scripts/playlists.py remove <name-or-id>
.venv/bin/python scripts/playlists.py remove <name-or-id> --delete-files
```

`add` fetches the playlist name from Spotify if you don't supply one. `remove`
only edits `playlists.json` by default; add `--delete-files` to also delete that
playlist's state folder and downloaded audio.

## Status

Safe, read-only status check:

```bash
.venv/bin/python scripts/status.py --json
.venv/bin/python scripts/status.py --json --playlist "My playlist #1"
```

If `download_running` is non-empty, wait — do not start a sync.

## Sync

Sync every configured playlist, one at a time:

```bash
cd /home/loren/Work/spotify-syncload
.venv/bin/python scripts/sync.py
```

Sync just one playlist:

```bash
.venv/bin/python scripts/sync.py --playlist "My playlist #1"
# or by id
.venv/bin/python scripts/sync.py --playlist 5AsQMFMqRw5QCoRQgAEexY
```

Other variants:

```bash
.venv/bin/python scripts/sync.py --dry-run
.venv/bin/python scripts/sync.py --no-repair
```

### Audio format

Pick the output format with `--format` (default `m4a`):

| Value | Result |
| --- | --- |
| `m4a` | Best AAC source, copied without re-encode; full cover/lyrics tags |
| `mp3` | Best source transcoded to 320 kbps MP3; full tags |
| `flac` | Best source transcoded to FLAC — **largest files**, full tags |
| `best` | Keep YouTube's original stream (usually Opus `.webm`), no re-encode; no tags |

YouTube does not offer true FLAC sources: `flac` is a lossless container around
the best available lossy stream. It maximizes file size, not real detail.

Changing format does not re-encode existing files; delete them or use
`download.py --force` to convert what is already on disk.

Repair is on by default: tracks with a saved YouTube ID whose file is missing
are re-downloaded. Low-confidence matches (`needs_review`) are kept and
downloaded; `review.csv` is refreshed after each sync.

## Manual commands (one playlist)

Every Spotify script accepts `--playlist <name-or-id>`:

```bash
.venv/bin/python spotify/scripts/sync.py --playlist "My playlist #1"
.venv/bin/python spotify/scripts/fetch.py --playlist "My playlist #1"
.venv/bin/python spotify/scripts/match.py --playlist "My playlist #1" --retry-missing
.venv/bin/python spotify/scripts/download.py --playlist "My playlist #1" --format flac --workers 4 --fragments 4
```

## Termux (Android)

Run the whole sync on the phone so downloads land directly in its Music folder.
The code finds `ffmpeg` on `PATH` (Termux: `$PREFIX/bin/ffmpeg`); override it
with `FFMPEG_BIN` if needed.

```bash
pkg update && pkg install python ffmpeg curl nodejs
termux-setup-storage
mkdir -p ~/storage/music/spotify-syncload

git clone https://github.com/mightbeloren/spotify-syncload.git ~/spotify-syncload
cd ~/spotify-syncload
python -m venv .venv
.venv/bin/pip install spotapi==1.2.8 yt-dlp==2026.11.23 \
  yt-dlp-ejs==0.8.0 mutagen==1.48.1 requests==2.34.2 \
  pymongo redis websockets

# Add this line to ~/.bashrc so it persists:
export SPOTIFY_DOWNLOADS_DIR="$HOME/storage/music/spotify-syncload"

.venv/bin/python scripts/status.py --json
termux-wake-lock
.venv/bin/python scripts/sync.py --format m4a
termux-wake-unlock
```

A fresh clone on the phone knows every saved YouTube match from the tracked
state files, but the old absolute file paths do not exist there. The first sync
therefore re-downloads the archive once into the phone's Music folder — no
manual copying needed. Keep the phone plugged in; use M4A, not FLAC.

## Agent instructions

- `AGENTS.md` — rules and command explanations for agents
- `.opencode/skills/spotify-syncload/SKILL.md` — OpenCode skill
- `/home/loren/Work/opencode.json` — registers the skill under `~/Work`
