# Cloud sync — single repository

One repository now holds everything:

- the Spotify playlist archive and its downloader
- the SoundCloud Likes archive and its downloader
- the combined sync/status commands
- the incremental MEGA API uploader

No sibling repositories are required, and **no MEGAcmd/CLI is installed**.

## Layout

```text
cloud-sync/
├── scripts/                  combined sync, status, repair, MEGA uploader
│   ├── sync.py
│   ├── status.py
│   ├── repair.py
│   ├── mega_upload.py
│   └── common.py
├── spotify/                  Spotify project (moved from spotify-archive)
│   ├── scripts/
│   ├── data/
│   └── music/My playlist #1/
├── soundcloud/               SoundCloud project (moved from soundcloud-archive)
│   ├── scripts/
│   ├── data/
│   ├── cookies/
│   └── music/Likes/
├── Music/
│   ├── Spotify/My Playlist #1  -> spotify/music/My playlist #1
│   └── Soundcloud/Likes        -> soundcloud/music/Likes
├── .venv/                    one venv for all Python work
└── data/ / .env              gitignored MEGA state and credentials
```

The `Music/...` entries are symlinks created by `scripts/common.py`; audio is
not duplicated. MEGA destinations are:

```text
/Audio/Spotify/My Playlist #1/
/Audio/Soundcloud/Likes/
```

## One-time setup

A project-local venv is already present. To recreate it:

```bash
cd /home/loren/Work/cloud-sync
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" TMPDIR="$PWD/.cache/tmp" \
  .venv/bin/python -m pip install \
    mega.py-v2 \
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
.venv/bin/python scripts/status.py --json --mega   # count remote MEGA files
.venv/bin/python scripts/status.py --json --live   # fetch current SoundCloud Likes
```

If `download_running` is non-empty, wait — do not start a sync.

## Usage

Check the playlist and Likes against files on disk, repair what is missing,
then upload both folders to MEGA:

```bash
cd /home/loren/Work/cloud-sync
.venv/bin/python scripts/sync.py
```

Common variants:

```bash
.venv/bin/python scripts/sync.py --download-only   # no MEGA upload
.venv/bin/python scripts/sync.py --upload-only     # only push current files
.venv/bin/python scripts/sync.py --dry-run         # print what would happen
.venv/bin/python scripts/sync.py --limit 5         # first 5 SoundCloud likes only
.venv/bin/python scripts/sync.py --sleep-requests 3 --fragments 1
.venv/bin/python scripts/sync.py --replace-changed # only when asked
.venv/bin/python scripts/sync.py --forget-session  # only when asked
.venv/bin/python scripts/sync.py --no-repair       # skip missing-file detection
```

Manual commands inside the single repo:

```bash
# Spotify only
.venv/bin/python spotify/scripts/sync.py
.venv/bin/python spotify/scripts/match.py --retry-review

# SoundCloud only
.venv/bin/python soundcloud/scripts/download_likes.py
.venv/bin/python soundcloud/scripts/download_likes.py --flat-playlist
.venv/bin/python soundcloud/scripts/download_likes.py --refresh-cookies
```

## Repair and review

Repair is on by default:

- **Spotify:** `status.csv` + `matches.csv` identify real tracks whose recorded
  file is missing or failed; those are re-downloaded with the saved YouTube ID.
  Low-confidence matches are kept and downloaded. `needs_review` is set when
  score < 0.70 or duration difference > 10s, and `spotify/data/review.csv` is
  regenerated every run.
- **SoundCloud:** current Likes are compared with expected numbered files;
  missing ids are removed from `soundcloud/data/downloaded.txt` and refetched.

The MEGA uploader skips files already present with the same name and size. It
never deletes remote files; changed files need `--replace-changed`.

## MEGA login

First real upload logs in and caches the session in `data/mega-session.json`
(chmod 600, gitignored). For agent-run sessions, create the gitignored `.env`
file yourself in your own terminal:

```bash
cd /home/loren/Work/cloud-sync
cat > .env <<'EOF'
MEGA_EMAIL=you@example.com
MEGA_PASSWORD=...
EOF
chmod 600 .env
```

Never paste the password into chat. The Python library does not support MEGA
two-factor authentication.

## Agent instructions

- `AGENTS.md` — full rules and command explanations for any agent
- `.opencode/skills/cloud-sync/SKILL.md` — OpenCode skill for sync/status work
- `/home/loren/Work/opencode.json` — registers the skill for sessions started
  anywhere under `~/Work`
