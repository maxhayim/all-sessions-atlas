"""Live status from cctop (https://github.com/st0012/cctop), a menu-bar app
that tracks running Claude Code, Codex, OpenCode and pi sessions through
hooks. It writes one JSON file per session to ~/.cctop/sessions/, and its
docs name reading those files as the way for other tools to see state.

Read only. A record counts as live when it is not hidden, not a
sub-agent, has no ended_at and its process still exists. Without cctop
nothing is marked live.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

from .core import env_path

# cctop "source" -> Atlas agent key. "cc" is confirmed against real
# records; cctop does not document the others, so the agent keys
# themselves are accepted as a best guess.
SOURCES = {"cc": "claude", "claude": "claude", "codex": "codex", "opencode": "opencode"}

STATUS_LABELS = {
    "working": ("●", "working"),
    "waiting_input": ("◐", "waiting"),
    "waiting": ("◐", "waiting"),
    "idle": ("○", "idle"),
}


@dataclass
class Live:
    status: str
    pid: int
    terminal: str = ""
    bundle_id: str = ""
    branch: str = ""

    @property
    def marker(self) -> str:
        symbol, label = STATUS_LABELS.get(self.status, ("●", self.status or "running"))
        return f"{symbol} {label}"


def root() -> Path:
    return Path(env_path("ATLAS_CCTOP_DIR", str(Path.home() / ".cctop")))


def _alive(pid) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, owned by someone else
    except OSError:
        return False
    return True


def sessions() -> Dict[Tuple[str, str], Live]:
    """(agent, session_id) -> Live, for sessions running right now."""
    found: Dict[Tuple[str, str], Live] = {}
    folder = root() / "sessions"
    if not folder.is_dir():
        return found
    for path in folder.glob("*.json"):
        try:
            rec = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        agent = SOURCES.get(str(rec.get("source") or ""))
        if not agent or rec.get("hidden") or rec.get("is_subagent") or rec.get("ended_at"):
            continue
        if not _alive(rec.get("pid")):
            continue
        term = rec.get("terminal") if isinstance(rec.get("terminal"), dict) else {}
        live = Live(
            status=str(rec.get("status") or ""),
            pid=rec["pid"],
            terminal=str(term.get("program") or ""),
            bundle_id=str(term.get("bundle_id") or ""),
            branch=str(rec.get("branch") or ""),
        )
        # harness_session_id is the agent's own, unaltered id; session_id
        # is cctop's sanitized copy. Index both.
        for key in (rec.get("harness_session_id"), rec.get("session_id")):
            if isinstance(key, str) and key:
                found[(agent, key)] = live
    return found


def lookup(agent: str, session_id: str) -> Optional[Live]:
    return sessions().get((agent, session_id))
