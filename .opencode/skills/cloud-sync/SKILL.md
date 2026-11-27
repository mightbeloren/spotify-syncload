---
name: Cloud Sync
description: Run or report the single-repo cloud-sync workflow for Spotify playlist, SoundCloud Likes, missing-file repair, and incremental MEGA API uploads.
---

# Cloud Sync

Use this when the user asks to sync, repair, upload, or check the status of
Spotify, SoundCloud Likes, or MEGA uploads.

Project root: `/home/loren/Work/cloud-sync`. Run all commands there. Read
`../../../AGENTS.md` first for the full rules.

This is a **single repo**: `spotify/` and `soundcloud/` live inside it. No sibling
projects are required.

## Non-negotiable rules

- Never ask the user to paste a MEGA password into chat.
- Never print `.env`, `data/mega-session.json`, cookies, or credential files.
- Never run `scripts/sync.py` while `status.download_running` is non-empty.
- A status request is read-only: no downloads or uploads.
- Do not use `--replace-changed`, `--forget-session`, or `--no-repair` unless
  explicitly requested.

## Step 1 — always check status first

```bash
cd /home/loren/Work/cloud-sync
.venv/bin/python scripts/status.py --json
```

Optional:

```bash
.venv/bin/python scripts/status.py --json --mega   # count remote MEGA files
.venv/bin/python scripts/status.py --json --live   # fetch current SoundCloud Likes
```

These are read-only and never prompt for credentials.

If `download_running` is non-empty, report progress and **stop**. Do not sync.

## Step 2 — choose the action

### Status only

Summarize without mutating anything:

- Spotify files vs playlist size and `missing_or_failed_on_disk`
- SoundCloud liked tracks, files on disk, missing count, downloader state
- MEGA session/env readiness; remote counts only if `--mega` was used

```text
Spotify: 358/358 files, 0 missing, 33 low-confidence matches
SoundCloud: 418 liked tracks, N files, M missing; downloader running/not running
MEGA: session/env ready or not
Action taken: none
```

### Preview

```bash
.venv/bin/python scripts/sync.py --dry-run
```

No download, upload, or login. Report the commands and counts.

### Full sync / repair / upload

Only when no downloader is active:

```bash
.venv/bin/python scripts/sync.py
```

It performs, in order:

1. Spotify missing-file repair using saved YouTube IDs
2. `spotify/data/review.csv` refresh
3. Spotify playlist sync with the existing scoring/confidence check
4. SoundCloud missing-like repair via `downloaded.txt`
5. SoundCloud new-likes download
6. Incremental MEGA upload of `Music/Spotify/My Playlist #1` and
   `Music/Soundcloud/Likes`

Low-confidence Spotify matches are kept, not discarded.

### Narrower actions

```bash
.venv/bin/python scripts/sync.py --download-only
.venv/bin/python scripts/sync.py --upload-only
.venv/bin/python scripts/sync.py --limit 5 --sleep-requests 3 --fragments 1
```

Use `--replace-changed` or `--forget-session` only on explicit request.

Direct sub-project commands:

```bash
.venv/bin/python spotify/scripts/sync.py
.venv/bin/python spotify/scripts/match.py --retry-review
.venv/bin/python soundcloud/scripts/download_likes.py
.venv/bin/python soundcloud/scripts/download_likes.py --refresh-cookies
```

## MEGA credentials

Check `mega.session_file_exists` and `mega.env_file_exists`. If neither is true,
do **not** start a real upload. Tell the user to create this file themselves:

```bash
cd /home/loren/Work/cloud-sync
cat > .env <<'EOF'
MEGA_EMAIL=you@example.com
MEGA_PASSWORD=...
EOF
chmod 600 .env
```

Alternatively they can set those variables in the shell launching OpenCode.
Never ask for the password in chat. MEGA 2FA is not supported by the library.

## Step 3 — verify after mutating commands

Re-run:

```bash
.venv/bin/python scripts/status.py --json
```

Then report changed counts and upload result lines.

## Fresh clone setup

If `.venv` is missing, ask before installing. Setup is in `../../../AGENTS.md`;
one venv covers all dependencies. A fresh clone has no audio, cookies, MEGA
session, or SoundCloud download archive, so the first real sync re-downloads
everything and needs MEGA credentials.

## Troubleshooting

- `status.py` fails: recreate the single venv from AGENTS.md.
- SoundCloud listing fails: refresh cookies with
  `soundcloud/scripts/download_likes.py --refresh-cookies`.
- MEGA login fails with 2FA: report that the Python API cannot complete it.
- Changed files skipped: explain `--replace-changed`; do not run it unasked.
- Low-confidence Spotify matches: see `spotify/data/review.csv`.
