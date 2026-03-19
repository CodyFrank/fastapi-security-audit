import copy
import fcntl
import json
import os
import tempfile
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ISSUES_FILE = DATA_DIR / "issues.json"
USERS_FILE = DATA_DIR / "users.json"


@contextmanager
def _file_lock(file_path: Path):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = file_path.with_suffix(f"{file_path.suffix}.lock")
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _read_json_unlocked(file_path: Path, default: Any):
    if not file_path.exists():
        return copy.deepcopy(default)

    content = file_path.read_text(encoding="utf-8").strip()
    if not content:
        return copy.deepcopy(default)

    return json.loads(content)


def _write_json_unlocked(file_path: Path, data: Any):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    file_descriptor, temp_path = tempfile.mkstemp(dir=DATA_DIR, suffix=".tmp")

    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as temp_file:
            json.dump(data, temp_file, indent=2)
            temp_file.write("\n")

        os.replace(temp_path, file_path)
    except Exception:
        os.unlink(temp_path)
        raise


def _load_collection(file_path: Path):
    with _file_lock(file_path):
        return _read_json_unlocked(file_path, [])


def _mutate_collection(file_path: Path, mutator: Callable[[list[dict[str, Any]]], Any]):
    with _file_lock(file_path):
        items = _read_json_unlocked(file_path, [])
        result = mutator(items)
        _write_json_unlocked(file_path, items)
        return result


def load_issues():
    return _load_collection(ISSUES_FILE)


def update_issues(mutator: Callable[[list[dict[str, Any]]], Any]):
    return _mutate_collection(ISSUES_FILE, mutator)


def load_users():
    return _load_collection(USERS_FILE)


def update_users(mutator: Callable[[list[dict[str, Any]]], Any]):
    return _mutate_collection(USERS_FILE, mutator)
