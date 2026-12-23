"""A small on-disk cache of parsed transcript summaries, keyed by file path
and invalidated by size and modification time. It keeps the browser quick
when transcripts add up to gigabytes.

Stored at $XDG_CACHE_HOME/all-sessions-atlas/ (default ~/.cache/...),
readable only by you. ATLAS_CACHE_DIR moves it; ATLAS_NO_CACHE=1 turns it off.
"""
from __future__ import annotations

import atexit
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Callable, Dict, Optional

from .core import Session

VERSION = 3  # bump when Session fields or their meaning change
_entries: Optional[Dict[str, dict]] = None
_dirty = False


def _file() -> Path:
    base = os.environ.get("ATLAS_CACHE_DIR") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache"), "all-sessions-atlas"
    )
    return Path(base) / f"index-v{VERSION}.json"


def _enabled() -> bool:
    return os.environ.get("ATLAS_NO_CACHE", "") not in ("1", "true", "yes")


def _load() -> Dict[str, dict]:
    global _entries
    if _entries is None:
        _entries = {}
        try:
            data = json.loads(_file().read_text())
            if isinstance(data, dict):
                _entries = data
        except (OSError, ValueError):
            pass
        atexit.register(_save)
    return _entries


def _save() -> None:
    if not _dirty or _entries is None:
        return
    path = _file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".index-")
        with os.fdopen(fd, "w") as f:
            json.dump(_entries, f)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError:
        pass


def cached(path: Path, loader: Callable[[Path], Optional[Session]]) -> Optional[Session]:
    if not _enabled():
        return loader(path)
    global _dirty
    try:
        st = path.stat()
    except OSError:
        return None
    key = str(path)
    stamp = [st.st_size, st.st_mtime_ns]
    entries = _load()
    hit = entries.get(key)
    if hit and hit.get("stamp") == stamp:
        try:
            return Session(**hit["session"])
        except (TypeError, KeyError):
            pass
    session = loader(path)
    if session is not None:
        entries[key] = {"stamp": stamp, "session": asdict(session)}
        _dirty = True
    return session
