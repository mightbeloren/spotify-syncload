# AGENTS.md — cloud-sync

## What this project is

`cloud-sync` is the single repository for syncing the Spotify playlist archive
to MEGA through the **MEGA HTTP API**. No MEGAcmd/CLI is used.

```text
cloud-sync/
├── scripts/
├── spotify/{scripts,data,music}
├── Music/
│   └── Spotify/My Playlist #1  -> spotify/music/My playlist #1
├── .venv/
└── data/ / .env
```

MEGA destination (playlist name read from `spotify/data/playlist_meta.json`):

```text
/Music/spotify/<playlist name>/
```

## Golden rules

1. **Never ask the user to paste a MEGA password into chat.** Use the gitignored
   `.env` file or env vars set by the user.
2. **Never print or commit** `data/mega-session.json`, `.env`, or any credential
   file.
3. A status request is **read-only**. Do not start a download or upload unless
   the user explicitly asks to sync/run/repair/upload.
4. Do not use `--replace-changed`, `--forget-session`, or `--no-repair` unless
   the user asks for that specific behavior.
5. Low-confidence Spotify matches are intentionally kept and downloaded. Do not
   discard them or re-match unless asked.
6. The uploader never deletes remote files. Remote deletions need explicit
   approval.

## Agent entry points

Commands assume the current directory is the project root:

```bash
cd /home/loren/Work/cloud-sync
```

### Status (safe, run first)

```bash
.venv/bin/python scripts/status.py --json
.venv/bin/python scripts/status.py --json --mega
```

- Default: local files and state files only.
- `--mega`: counts remote files using the cached session only; never prompts.

Key fields:

| Field | Meaning |
| --- | --- |
| `download_running` | If non-empty, do not sync. |
| `spotify.wanted_items` / `spotify.status_ok` | Playlist size vs downloaded count. |
| `spotify.missing_or_failed_on_disk` | Tracks sync will re-download. |
| `spotify.needs_review` | Low-confidence matches; see `spotify/data/review.csv`. |
| `mega.session_file_exists` | If false, a real upload needs credentials. |
| `mega.env_file_exists` | If true, `.env` has credentials for agent-run uploads. |

### Preview

```bash
.venv/bin/python scripts/sync.py --dry-run
```

Prints commands and file counts. No download, upload, or login.

### Full sync (repair + download + upload)

```bash
.venv/bin/python scripts/sync.py
```

It:

1. Re-downloads Spotify tracks missing on disk via saved YouTube IDs.
2. Refreshes `spotify/data/review.csv`.
3. Runs the Spotify playlist sync with the existing scoring/confidence check.
4. Uploads new files to `/Music/spotify/<playlist name>/` on MEGA, skipping
   identical remote files.

### Variants

```bash
.venv/bin/python scripts/sync.py --download-only
.venv/bin/python scripts/sync.py --upload-only
.venv/bin/python scripts/sync.py --replace-changed   # only on explicit request
.venv/bin/python scripts/sync.py --forget-session   # only on explicit request
.venv/bin/python scripts/sync.py --no-repair        # only on explicit request
```

### Direct sub-project commands

```bash
.venv/bin/python spotify/scripts/sync.py
.venv/bin/python spotify/scripts/match.py --retry-review
.venv/bin/python spotify/scripts/match.py --retry-missing
.venv/bin/python spotify/scripts/download.py --format m4a --workers 4 --fragments 4
```

## MEGA login handling

First real upload caches the session in `data/mega-session.json` (mode 0600).
For agent-run sessions, an interactive prompt is not usable. Check
`status.mega.env_file_exists`; if false, tell the user to create this file
themselves in their own terminal:

```bash
cd /home/loren/Work/cloud-sync
cat > .env <<'EOF'
MEGA_EMAIL=you@example.com
MEGA_PASSWORD=...
EOF
chmod 600 .env
```

The script reads those variables from `.env`, or from the environment of the
shell that launched OpenCode. `.env` is gitignored. The Python library does not
support MEGA 2FA; report that instead of working around it.

## Fresh clone setup

System tools: `curl` and `ffmpeg`.

One venv for everything:

```bash
cd ~/Work/cloud-sync
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" \
  .venv/bin/python -m pip install \
    mega.py-v2 spotapi==1.2.8 yt-dlp==2026.11.23 yt-dlp-ejs==0.8.0 \
    mutagen==1.48.1 requests==2.34.2 pymongo redis websockets
```

A fresh clone has no audio, MEGA session, or Spotify state CSVs. The first real
sync re-downloads everything and needs MEGA credentials. Ask before doing that.

## Reporting format

```text
Spotify: 357/357 files, 0 missing, 34 low-confidence matches
MEGA: session/env ready or not; remote folders checked or not
Action taken: none / dry-run / full sync / upload-only
```

If `download_running` is non-empty, say so first.

## Related files

- `README.md` — human-facing commands and behavior.
- `scripts/status.py` — read-only report with `--json`.
- `scripts/sync.py` — the combined workflow entry point.
- `scripts/repair.py` — missing-file detection and review refresh.
- `scripts/mega_upload.py` — incremental MEGA API uploader.
- `scripts/common.py` — paths, internal symlink, subprocess helper.
- `spotify/README.md` — sub-project details.
- `.opencode/skills/cloud-sync/SKILL.md` — OpenCode skill.
- `/home/loren/Work/opencode.json` — registers the skill under `~/Work`.
