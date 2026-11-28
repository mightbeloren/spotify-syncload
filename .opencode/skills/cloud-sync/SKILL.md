---
name: Cloud Sync
description: Run or report the Spotify playlist sync for the cloud-sync repo.
---

# Cloud Sync

Use this when the user asks to sync, repair, download, or check the status of
the Spotify playlist archive.

Project root: `/home/loren/Work/cloud-sync`. Run all commands there. Read
`../../../AGENTS.md` first for the full rules.

## Non-negotiable rules

- A status request is read-only: no downloads.
- Do not use `--no-repair` unless explicitly requested.
- Never print or commit credential files.

## Step 1 — always check status first

```bash
cd /home/loren/Work/cloud-sync
.venv/bin/python scripts/status.py --json
```

This is read-only. If `download_running` is non-empty, report progress and
**stop**. Do not sync.

## Step 2 — choose the action

### Status only

Summarize without mutating anything:

- Spotify files vs playlist size and `missing_or_failed_on_disk`

```text
Spotify: 357/357 files, 0 missing, 34 low-confidence matches
Action taken: none
```

### Preview

```bash
.venv/bin/python scripts/sync.py --dry-run
```

No download. Report the commands and counts.

### Full sync / repair / download

```bash
.venv/bin/python scripts/sync.py
```

It performs, in order:

1. Spotify missing-file repair using saved YouTube IDs
2. `spotify/data/review.csv` refresh
3. Spotify playlist sync with the existing scoring/confidence check

Low-confidence Spotify matches are kept, not discarded.

### Direct sub-project commands

```bash
.venv/bin/python spotify/scripts/sync.py
.venv/bin/python spotify/scripts/match.py --retry-review
.venv/bin/python spotify/scripts/match.py --retry-missing
.venv/bin/python spotify/scripts/download.py --format m4a --workers 4 --fragments 4
```

## Step 3 — verify after mutating commands

Re-run:

```bash
.venv/bin/python scripts/status.py --json
```

Then report changed counts and download result lines.

## Fresh clone setup

If `.venv` is missing, ask before installing. Setup is in `../../../AGENTS.md`.
A fresh clone has no audio or Spotify state CSVs, so the first real sync
re-downloads everything.

## Troubleshooting

- `status.py` fails: recreate the venv from AGENTS.md.
- Low-confidence Spotify matches: see `spotify/data/review.csv`.
