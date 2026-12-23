"""Names you give sessions in Atlas, for agents that have no naming command
of their own (Codex, OpenCode). Claude Code names its own sessions.

Codex and OpenCode can rename a session from inside it (/rename), but
neither takes a name when a new session starts.

A new session is named before its agent starts, when its id is not known
yet. So Atlas notes a *pending* name (agent, folder, start time) and, the
next time it lists sessions, gives it to the first session of that agent
created in that folder after the start. Renames are stored by id at once.

Each stored name also notes the agent's own name at that moment. If the
agent's name changes later (a /rename inside the session), the agent's
newer name wins and Atlas forgets its own.

Stored at $XDG_STATE_HOME/all-sessions-atlas/names.json (default
~/.local/state/...), readable only by you. ATLAS_STATE_DIR moves it.
"""
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Dict, List

from .core import Session

PENDING_FOR = 24 * 3600   # a pending name not claimed within a day is dropped
EARLY = 5                 # seconds of clock slack before the launch


def _path() -> Path:
    base = os.environ.get("ATLAS_STATE_DIR") or os.path.join(
        os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state"),
        "all-sessions-atlas",
    )
    return Path(base) / "names.json"


def _load() -> Dict:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("names", {})
            data.setdefault("pending", [])
            return data
    except (OSError, ValueError):
        pass
    return {"names": {}, "pending": []}


def _save(data: Dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".names-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def _placeholder(name) -> bool:
    """No real name yet: none, or OpenCode's default "New session - <time>"."""
    return not name or name.startswith(("New session - ", "Child session - "))


def remember_new(agent: str, cwd: str, name: str) -> None:
    """Note the name for the session this agent is about to create in cwd."""
    data = _load()
    data["pending"].append({"agent": agent, "cwd": os.path.realpath(cwd) if cwd else "",
                            "started": time.time(), "name": name})
    _save(data)


def rename(agent: str, session_id: str, name: str, path: str = "") -> None:
    """Rename from outside the session. Claude Code: add the same two name
    records its /rename writes to the end of the transcript, so Claude's own
    picker shows the name too. Other agents: Atlas keeps the name."""
    if agent == "claude":
        if not path or not os.path.isfile(path):
            raise OSError(f"no transcript at {path!r}")
        records = [{"type": "custom-title", "customTitle": name, "sessionId": session_id},
                   {"type": "agent-name", "agentName": name, "sessionId": session_id}]
        with open(path, "rb") as f:
            ends_cleanly = True
            if f.seek(0, os.SEEK_END) > 0:
                f.seek(-1, os.SEEK_END)
                ends_cleanly = f.read(1) == b"\n"
        with open(path, "a", encoding="utf-8") as f:   # append only, like Claude Code
            f.write(("" if ends_cleanly else "\n")
                    + "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in records))
        return
    data = _load()
    # The agent's own name is noted on the next listing (seen: unknown yet).
    data["names"][f"{agent}:{session_id}"] = {"name": name, "seen": None, "pending_seen": True}
    _save(data)


def apply(sessions: List[Session]) -> None:
    """Give sessions the names stored for them, claiming pending ones."""
    data = _load()
    now = time.time()
    changed = False
    named = data["names"]
    keep = []
    for p in sorted(data["pending"], key=lambda p: p.get("started", 0)):
        if now - p.get("started", 0) > PENDING_FOR:
            changed = True
            continue
        candidates = [
            s for s in sessions
            if s.agent == p.get("agent")
            and f"{s.agent}:{s.session_id}" not in named
            and (os.path.realpath(s.cwd) if s.cwd else "") == p.get("cwd")
            and (s.created or s.mtime) >= p.get("started", 0) - EARLY
        ]
        if candidates:
            first = min(candidates, key=lambda s: s.created or s.mtime)
            named[f"{first.agent}:{first.session_id}"] = {"name": p.get("name", ""), "seen": first.name}
            changed = True
        else:
            keep.append(p)
    data["pending"] = keep
    for s in sessions:
        key = f"{s.agent}:{s.session_id}"
        entry = named.get(key)
        if not entry:
            continue
        if isinstance(entry, str):        # older store: note the agent's name now
            entry = named[key] = {"name": entry, "seen": s.name}
            changed = True
        elif entry.pop("pending_seen", False):
            entry["seen"] = s.name
            changed = True
        elif s.name != entry.get("seen"):
            if _placeholder(entry.get("seen")):
                # The agent's first automatic name (Codex names a thread after
                # its first message, OpenCode replaces "New session - …"):
                # not a rename, so Atlas's name stays.
                entry["seen"] = s.name
            else:
                # Renamed inside the agent since Atlas named it: the agent wins.
                del named[key]
                changed = True
                continue
            changed = True
        if entry.get("name"):
            s.name = entry["name"]
    if changed:
        _save(data)
