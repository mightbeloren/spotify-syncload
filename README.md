# Cloud sync — Spotify playlist archive

One repository holds the Spotify playlist archive and its downloader. The
playlist is read from Spotify, candidates are found on YouTube with confidence
scoring, and audio is downloaded locally with embedded thumbnail and lyrics.

## Layout

```text
cloud-sync/
├── scripts/                  sync, status, repair helpers
│   ├── sync.py
│   ├── status.py
│   ├── repair.py
│   └── common.py
├── spotify/                  Spotify archive and downloader
│   ├── scripts/
│   ├── data/
│   └── music/My playlist #1/
├── Music/
│   └── Spotify/My Playlist #1  -> spotify/music/My playlist #1
└── .venv/                    one venv for all Python work
```

The `Music/...` entry is a symlink created by `scripts/common.py`; audio is not
duplicated.

## One-time setup

A project-local venv is already present. To recreate it:

```bash
cd /home/loren/Work/cloud-sync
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

System tools still needed: `curl` and `ffmpeg` (`yt-dlp` lives in the venv).

## Status

Safe, read-only status check:

```bash
cd /home/loren/Work/cloud-sync
.venv/bin/python scripts/status.py --json
```

If `download_running` is non-empty, wait — do not start a sync.

## Usage

Check the playlist against files on disk, repair what is missing, and download:

```bash
cd /home/loren/Work/cloud-sync
.venv/bin/python scripts/sync.py
```

Common variants:

```bash
.venv/bin/python scripts/sync.py --dry-run     # print what would happen
.venv/bin/python scripts/sync.py --no-repair   # skip missing-file detection
```

Manual Spotify-only commands:

```bash
.venv/bin/python spotify/scripts/sync.py
.venv/bin/python spotify/scripts/match.py --retry-review
.venv/bin/python spotify/scripts/match.py --retry-missing
.venv/bin/python spotify/scripts/download.py --format m4a --workers 4 --fragments 4
```

## Repair and review

Repair is on by default:

- `status.csv` + `matches.csv` identify real tracks whose recorded file is
  missing or failed; those are re-downloaded with the saved YouTube ID.
- Low-confidence matches are kept and downloaded. `needs_review` is set when
  score < 0.70 or duration difference > 10s, and `spotify/data/review.csv` is
  regenerated every run.

## Agent instructions

- `AGENTS.md` — full rules and command explanations for any agent
- `.opencode/skills/cloud-sync/SKILL.md` — OpenCode skill for sync/status work
- `/home/loren/Work/opencode.json` — registers the skill for sessions started
  anywhere under `~/Work`
