# SoundCloud Likes archive

This is the SoundCloud part of the single `cloud-sync` repository. It is not a
standalone project anymore; use the root venv at `../.venv`.

It archives individual tracks from your SoundCloud **Likes** with metadata and
embedded cover art. Liked playlists/sets are skipped, never followed.

## Layout

- `scripts/download_likes.py` — lists Likes, filters sets, downloads tracks
- `cookies/soundcloud.txt` — exported browser session (gitignored)
- `data/downloaded.txt` — yt-dlp download archive, so re-runs skip existing tracks
- `data/likes-tracks.txt` — generated batch file of liked track URLs (gitignored)
- `music/Likes/` — finished audio files
- `.cache/` — yt-dlp/temp caches, redirected here by the script

## Download / update

Be logged into SoundCloud in Firefox (or another supported browser), then:

```bash
cd /home/loren/Work/cloud-sync
.venv/bin/python soundcloud/scripts/download_likes.py
```

The script:

1. Exports cookies from the browser to `cookies/soundcloud.txt` if needed.
2. Resolves `soundcloud.com/you/likes` to your real `/<username>/likes` URL.
3. Lists Likes, keeps only individual tracks, skips playlists/sets.
4. Downloads to `music/Likes/` as `NNN - uploader - title.ext` with metadata and
   cover art.

Re-runs download only new likes; the archive is additive.

## Manual commands

```bash
cd /home/loren/Work/cloud-sync

# List all Likes entries, no download
.venv/bin/python soundcloud/scripts/download_likes.py --flat-playlist

# First N liked tracks only
.venv/bin/python soundcloud/scripts/download_likes.py --limit 3

# Print commands without running them
.venv/bin/python soundcloud/scripts/download_likes.py --dry-run

# Re-export cookies after logging out/in
.venv/bin/python soundcloud/scripts/download_likes.py --refresh-cookies

# Different browser / URL
.venv/bin/python soundcloud/scripts/download_likes.py --browser chrome
.venv/bin/python soundcloud/scripts/download_likes.py --url https://soundcloud.com/<username>/likes

# Slower downloads if rate-limited
.venv/bin/python soundcloud/scripts/download_likes.py --sleep-requests 3 --fragments 1

# Quality preference
.venv/bin/python soundcloud/scripts/download_likes.py --format 'bestaudio[ext=m4a]/bestaudio/best'
```

## Notes

- The script prefers `yt-dlp` from the repo's `.venv`, falling back to system
  `yt-dlp`.
- `cookies/soundcloud.txt` contains your session and is gitignored. If it ever
  gets committed, delete it and revoke the session.
- Go+–only tracks may produce a 30-second preview; some uploads block download.
- The combined `scripts/sync.py` repairs deleted files by checking numbered
  filenames and un-archiving missing ids.
