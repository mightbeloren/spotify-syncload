# AGENTS.md — cloud-sync

## What this project is

`cloud-sync` is the single repository for the Spotify playlist archive. It reads
the playlist, finds YouTube candidates with confidence scoring, and downloads
audio locally with embedded thumbnail and lyrics. It does not upload anywhere.

```text
cloud-sync/
├── scripts/
├── spotify/{scripts,data,music}
├── Music/
│   └── Spotify/My Playlist #1  -> spotify/music/My playlist #1
├── .venv/
└── .cache/
```

## Golden rules

1. A status request is **read-only**. Do not start a download unless the user
   explicitly asks to sync/run/repair/download.
2. Do not use `--no-repair` unless the user asks for that specific behavior.
3. Low-confidence Spotify matches are intentionally kept and downloaded. Do not
   discard them or re-match unless asked.
4. Never print or commit credential files. There are no upload credentials in
   this project.

## Agent entry points

Commands assume the current directory is the project root:

```bash
cd /home/loren/Work/cloud-sync
```

### Status (safe, run first)

```bash
.venv/bin/python scripts/status.py --json
```

Key fields:

| Field | Meaning |
| --- | --- |
| `download_running` | If non-empty, do not sync. |
| `spotify.wanted_items` / `spotify.status_ok` | Playlist size vs downloaded count. |
| `spotify.missing_or_failed_on_disk` | Tracks sync will re-download. |
| `spotify.needs_review` | Low-confidence matches; see `spotify/data/review.csv`. |

### Preview

```bash
.venv/bin/python scripts/sync.py --dry-run
```

Prints commands and counts. No download.

### Full sync (repair + download)

```bash
.venv/bin/python scripts/sync.py
```

It:

1. Re-downloads Spotify tracks missing on disk via saved YouTube IDs.
2. Refreshes `spotify/data/review.csv`.
3. Runs the Spotify playlist sync with the existing scoring/confidence check.

### Variants

```bash
.venv/bin/python scripts/sync.py --no-repair  # only on explicit request
```

### Direct sub-project commands

```bash
.venv/bin/python spotify/scripts/sync.py
.venv/bin/python spotify/scripts/match.py --retry-review
.venv/bin/python spotify/scripts/match.py --retry-missing
.venv/bin/python spotify/scripts/download.py --format m4a --workers 4 --fragments 4
```

## Fresh clone setup

System tools: `curl` and `ffmpeg`.

One venv for everything:

```bash
cd ~/Work/cloud-sync
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" \
  .venv/bin/python -m pip install \
    spotapi==1.2.8 yt-dlp==2026.11.23 yt-dlp-ejs==0.8.0 \
    mutagen==1.48.1 requests==2.34.2 pymongo redis websockets
```

A fresh clone has no audio or Spotify state CSVs. The first real sync
re-downloads everything.

## Reporting format

```text
Spotify: 357/357 files, 0 missing, 34 low-confidence matches
Action taken: none / dry-run / full sync
```

If `download_running` is non-empty, say so first.

## Related files

- `README.md` — human-facing commands and behavior.
- `scripts/status.py` — read-only report with `--json`.
- `scripts/sync.py` — the workflow entry point.
- `scripts/repair.py` — missing-file detection and review refresh.
- `scripts/common.py` — paths, internal symlink, subprocess helper.
- `spotify/README.md` — sub-project details.
- `.opencode/skills/cloud-sync/SKILL.md` — OpenCode skill.
- `/home/loren/Work/opencode.json` — registers the skill under `~/Work`.
