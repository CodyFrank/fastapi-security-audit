"""
File-backed storage with two concurrency guarantees:

1. Serialised read-modify-write
   Per-file RLocks. Routes MUST wrap load→mutate→save in the matching
   lock so concurrent requests can't interleave and drop writes.
   FastAPI runs sync `def` endpoints in a threadpool, so this is a real
   race under normal load — not just under attack.

2. Crash-safe writes
   `_save_json` writes to a sibling temp file, fsyncs, then
   `os.replace()`s over the target. `os.replace` is atomic on POSIX
   and Windows: readers see either the old file or the new one, never
   a truncated intermediate.

Limits: locks are in-process. If you scale to multiple uvicorn workers
(`--workers N`) or multiple containers, switch to SQLite/Postgres —
file locks across processes are a footgun.
"""
import json
import os
import tempfile
import threading
from pathlib import Path

DATA_DIR = Path("data")
DATA_FILE = DATA_DIR / "issues.json"
USERS_FILE = DATA_DIR / "users.json"

# One lock per file so issue writes don't block user writes.
# RLock (re-entrant) so a caller already holding the lock can safely
# call load_data()/save_data() which also acquire it.
issues_lock = threading.RLock()
users_lock = threading.RLock()


def _load_json(path: Path, default):
    if path.exists():
        with open(path, "r") as f:
            content = f.read()
            if content.strip():
                return json.loads(content)
    return default


def _save_json(path: Path, data):
    """
    Atomic write: temp file in the same directory → fsync → os.replace.

    Same-directory temp is required because os.replace is only atomic
    within a single filesystem. fsync ensures bytes hit disk before the
    rename, so a power cut can't leave us pointing at an empty inode.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        # Don't leak temp files if the write or rename fails.
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


# --- Issues ---------------------------------------------------------------

def load_data():
    with issues_lock:
        return _load_json(DATA_FILE, default=[])


def save_data(data):
    with issues_lock:
        _save_json(DATA_FILE, data)


# --- Users ----------------------------------------------------------------
# Stored as a dict keyed by username for O(1) lookup:
#   { "<username>": {"id": ..., "username": ..., "hashed_password": ...,
#                    "is_admin": ..., "created_at": ...} }

def load_users() -> dict:
    with users_lock:
        return _load_json(USERS_FILE, default={})


def save_users(users: dict):
    with users_lock:
        _save_json(USERS_FILE, users)


def get_user(username: str) -> dict | None:
    return load_users().get(username)
