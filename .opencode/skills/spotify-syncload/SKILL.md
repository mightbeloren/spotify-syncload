---
name: Spotify Syncload
description: Run or report Spotify playlist syncs for the spotify-syncload repo.
---

# Spotify Syncload

Use this when the user asks to sync, repair, download, manage playlists, or
check the status of the Spotify archive.

Project root: `/home/loren/Work/spotify-syncload`. Run all commands there. Read
`../../../AGENTS.md` first for the full rules.

## Non-negotiable rules

- A status request is read-only: no downloads.
- Do not use `--no-repair` unless explicitly requested.
- `--delete-files` on `playlists.py remove` deletes local audio/state; use it
  only on explicit request.

## Step 1 — always check status first

```bash
cd /home/loren/Work/spotify-syncload
.venv/bin/python scripts/status.py --json
```

Optional: add `--playlist <name-or-id>` for one playlist. If `download_running`
is non-empty, report progress and **stop**. Do not sync.

## Step 2 — choose the action

### Status only

Summarize per playlist: wanted vs audio files, missing, low-confidence matches.

```text
Spotify: <audio>/<wanted> files, 0 missing, 34 low-confidence matches
Action taken: none
```

### Preview

```bash
.venv/bin/python scripts/sync.py --dry-run
```

No download. Report the commands and counts.

### Full sync / repair / download

```bash
.venv/bin/python scripts/sync.py                     # all playlists
.venv/bin/python scripts/sync.py --playlist <name>   # one playlist
.venv/bin/python scripts/sync.py --format flac      # largest files
```

Per playlist it repairs missing files via saved YouTube IDs, fetches new items,
matches them, downloads into `spotify/downloads/<playlist name>/`, and refreshes
`review.csv`. Low-confidence matches are kept, not discarded.

Formats: `m4a` (default), `mp3` (320k), `flac` (largest), `best` (original
stream, no embedded tags). FLAC is a transcode of YouTube's best lossy stream.

### Playlist management

```bash
.venv/bin/python scripts/playlists.py list
.venv/bin/python scripts/playlists.py add <spotify-url-or-id> [name]
.venv/bin/python scripts/playlists.py remove <name-or-id>
```

`remove` only edits `playlists.json` unless `--delete-files` is given.

### Direct sub-project commands

Each accepts `--playlist <name-or-id>`:

```bash
.venv/bin/python spotify/scripts/sync.py --playlist <name>
.venv/bin/python spotify/scripts/fetch.py --playlist <name>
.venv/bin/python spotify/scripts/match.py --playlist <name> --retry-missing
.venv/bin/python spotify/scripts/download.py --playlist <name> --format m4a --workers 4 --fragments 4
```

## Step 3 — verify after mutating commands

```bash
.venv/bin/python scripts/status.py --json
```

Then report the changed counts.

## Fresh clone setup

If `.venv` is missing, ask before installing. Setup is in `../../../AGENTS.md`.

## Termux (Android)

The full workflow runs in Termux. `SPOTIFY_DOWNLOADS_DIR` points downloads at
the phone's Music folder (e.g. `$HOME/storage/music/spotify-syncload`); set it
in `~/.bashrc`. ffmpeg is found on `PATH`, or override with `FFMPEG_BIN`. Run
`termux-wake-lock` during a sync. The first sync on the phone re-downloads the
archive once into that folder. Prefer `--format m4a` on a phone.

## Troubleshooting

- `status.py` fails: recreate the venv from AGENTS.md.
- Low-confidence matches: see that playlist's `review.csv` in
  `spotify/data/playlists/<id>/`.
