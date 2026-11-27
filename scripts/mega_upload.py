"""MEGA API client and incremental uploader (no MEGAcmd required).

Uses the maintained `mega.py-v2` Python library. Credentials come from the
MEGA_EMAIL / MEGA_PASSWORD environment variables or an interactive prompt;
the resulting session is cached locally with 0600 permissions.
"""
from __future__ import annotations

import getpass
import json
import os
from pathlib import Path

from mega import Mega
from mega.errors import RequestError

from common import DATA, ROOT

SESSION_PATH = DATA / "mega-session.json"
ENV_PATH = ROOT / ".env"


def _load_env_file() -> None:
    """Load MEGA_EMAIL / MEGA_PASSWORD from a gitignored .env if present."""
    if not ENV_PATH.exists():
        return
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key in {"MEGA_EMAIL", "MEGA_PASSWORD"}:
            os.environ.setdefault(key, value.strip().strip("\"'"))


def forget_session() -> None:
    if SESSION_PATH.exists():
        SESSION_PATH.unlink()
        print("[mega] removed cached session")


def _cached_client(forget_bad: bool = True) -> Mega | None:
    if not SESSION_PATH.exists():
        return None
    try:
        payload = json.loads(SESSION_PATH.read_text(encoding="utf-8"))
        client = Mega()
        client.sid = payload["sid"]
        client.master_key = payload["master_key"]
        client._trash_folder_node_id = client.get_node_by_type(4)[0]
        client.get_files()
        return client
    except Exception:
        if forget_bad:
            forget_session()
        return None


def _save_session(client: Mega) -> None:
    SESSION_PATH.write_text(
        json.dumps({"sid": client.sid, "master_key": client.master_key}),
        encoding="utf-8",
    )
    os.chmod(SESSION_PATH, 0o600)


def get_client(dry_run: bool = False) -> Mega | None:
    """Return a logged-in MEGA client, or None in dry-run mode."""
    if dry_run:
        print("[mega] dry-run: no login, no uploads")
        return None

    client = _cached_client()
    if client is not None:
        print("[mega] using cached session")
        return client

    _load_env_file()
    email = os.environ.get("MEGA_EMAIL") or input("MEGA email: ").strip()
    password = os.environ.get("MEGA_PASSWORD") or getpass.getpass("MEGA password: ")
    client = Mega()
    try:
        client.login(email, password)
    except RequestError as exc:
        raise RuntimeError(
            f"MEGA login failed ({exc}). If two-factor authentication is enabled, "
            "this Python API client cannot complete the second factor."
        ) from exc
    _save_session(client)
    print("[mega] logged in; session cached in data/mega-session.json")
    return client


def _folder_handle(files: dict, parent: str, name: str, created: dict) -> str | None:
    key = (parent, name)
    if key in created:
        return created[key]
    for node in files.values():
        attrs = node.get("a") or {}
        if node.get("p") == parent and node.get("t") == 1 and attrs.get("n") == name:
            return node["h"]
    return None


def _ensure_folder(client: Mega, files: dict, parts: list[str], created: dict) -> str:
    parent = client.root_id
    for part in parts:
        handle = _folder_handle(files, parent, part, created)
        if handle is None:
            response = client._mkdir(part, parent)
            handle = response["f"][0]["h"]
            created[(parent, part)] = handle
        parent = handle
    return parent


def _files_at(files: dict, parent: str) -> dict[str, dict]:
    result = {}
    for node in files.values():
        attrs = node.get("a") or {}
        if node.get("p") == parent and node.get("t") == 0 and attrs.get("n"):
            result[attrs["n"]] = node
    return result


def upload_tree(
    client: Mega,
    local_root: Path,
    remote_parts: list[str],
    dry_run: bool = False,
    replace_changed: bool = False,
) -> tuple[int, int]:
    """Upload new files under remote_parts. Returns (uploaded, skipped)."""
    local_root = Path(local_root)
    if not local_root.exists():
        print(f"[mega] missing local folder: {local_root}")
        return 0, 0

    if dry_run:
        count = sum(
            1
            for dirpath, _dirnames, filenames in os.walk(local_root, followlinks=True)
            for name in filenames
            if not name.startswith(".")
        )
        print(f"[mega] would upload up to {count} file(s) from {local_root}")
        return 0, count

    created: dict[tuple[str, str], str] = {}
    files = client.get_files()
    root_handle = _ensure_folder(client, files, remote_parts, created)

    # Create all remote folders first, then refresh the node list once.
    dir_map: dict[Path, str] = {}
    for dirpath, _dirnames, _filenames in os.walk(local_root, followlinks=True):
        current = Path(dirpath)
        rel = current.relative_to(local_root)
        if rel == Path("."):
            dir_map[current] = root_handle
        else:
            dir_map[current] = _ensure_folder(
                client, files, remote_parts + list(rel.parts), created
            )

    files = client.get_files()
    uploaded = skipped = failed = 0
    for local_dir, parent in dir_map.items():
        existing = _files_at(files, parent)
        for path in sorted(local_dir.iterdir()):
            if not path.is_file() or path.name.startswith("."):
                continue
            size = path.stat().st_size
            node = existing.get(path.name)
            if node is not None:
                remote_size = int(node.get("s") or 0)
                if remote_size == size:
                    skipped += 1
                    continue
                if not replace_changed:
                    print(f"[mega] skipped changed file (use --replace-changed): {path.name}")
                    skipped += 1
                    continue
                print(f"[mega] replacing changed file: {path.name}")
                client.delete(node["h"])
            try:
                print(f"[mega] uploading {path.name} ({size / 1048576:.1f} MiB)", flush=True)
                client.upload(str(path), dest=parent, dest_filename=path.name)
                uploaded += 1
            except Exception as exc:
                failed += 1
                print(f"[mega] FAILED {path.name}: {type(exc).__name__}: {exc}")

    print(
        f"[mega] {local_root}: uploaded={uploaded} skipped={skipped} failed={failed}"
    )
    return uploaded, skipped
