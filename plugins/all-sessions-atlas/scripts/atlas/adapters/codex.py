"""OpenAI Codex CLI: one JSONL "rollout" per session in
$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<time>-<id>.jsonl, with thread
names kept in $CODEX_HOME/session_index.jsonl. Archived sessions
(archived_sessions/) are left out, as Codex's own picker does."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

from ..cache import cached
from ..core import NO_PREVIEW, Session, env_path, one_line


def _started(path: Path) -> float:
    """rollout-YYYY-MM-DDTHH-MM-SS-<uuid>.jsonl: the start, in local time."""
    import time
    try:
        return time.mktime(time.strptime(path.name[8:27], "%Y-%m-%dT%H-%M-%S"))
    except (ValueError, OverflowError):
        return 0.0

KEY = "codex"
LABEL = "Codex"
CLI = "codex"

# Codex injects these as "user" messages before the real first prompt.
INJECTED_PREFIXES = (
    "# AGENTS.md instructions",
    "<environment_context",
    "<user_instructions",
    "<permissions",
    "<INSTRUCTIONS>",
    "<user_shell_command",
    "<turn_aborted",
)


def home() -> Path:
    default = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")
    return Path(env_path("ATLAS_CODEX_DIR", default))


def _lines(path: Path) -> Iterator[dict]:
    try:
        with path.open("r", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    yield obj
    except OSError:
        return


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            c.get("text", "") for c in content if isinstance(c, dict) and isinstance(c.get("text"), str)
        )
    return ""


def thread_names() -> Dict[str, str]:
    """id -> thread name, newest entry winning."""
    names: Dict[str, Tuple[str, str]] = {}
    for obj in _lines(home() / "session_index.jsonl"):
        sid, name = obj.get("id"), obj.get("thread_name")
        if not sid or not name:
            continue
        stamp = str(obj.get("updated_at") or "")
        if sid not in names or stamp >= names[sid][0]:
            names[sid] = (stamp, name)
    return {sid: name for sid, (_, name) in names.items()}


def _message(obj: dict) -> Optional[Tuple[str, str]]:
    if obj.get("type") != "response_item":
        return None
    p = obj.get("payload") or {}
    if p.get("type") != "message" or p.get("role") not in ("user", "assistant"):
        return None
    text = " ".join(_text(p.get("content")).split())
    if not text:
        return None
    if p["role"] == "user" and text.startswith(INJECTED_PREFIXES):
        return None
    return p["role"], text


def load(path: Path, names: Dict[str, str]) -> Optional[Session]:
    try:
        st = path.stat()
        mtime = st.st_mtime
        created = getattr(st, "st_birthtime", 0.0) or _started(path) or mtime
    except OSError:
        return None
    sid = None
    cwd = ""
    preview = None
    messages = 0
    used = None
    window = None
    for obj in _lines(path):
        kind = obj.get("type")
        p = obj.get("payload") or {}
        if kind == "session_meta" and sid is None:
            sid = p.get("id") or p.get("session_id")
            cwd = p.get("cwd") or ""
            continue
        if kind == "event_msg" and p.get("type") == "token_count":
            info = p.get("info") or {}
            last = info.get("last_token_usage") or {}
            if last.get("input_tokens"):
                used = last["input_tokens"]
            if info.get("model_context_window"):
                window = info["model_context_window"]
            continue
        msg = _message(obj)
        if msg:
            messages += 1
            if msg[0] == "user" and preview is None:
                preview = one_line(msg[1])
    if not sid:
        # rollout-YYYY-MM-DDTHH-MM-SS-<uuid>.jsonl: the uuid is 5 dash groups
        sid = "-".join(path.stem.split("-")[-5:])
    return Session(
        agent=KEY,
        session_id=sid,
        path=str(path),
        cwd=cwd,
        mtime=mtime,
        created=created,
        preview=preview or NO_PREVIEW,
        name=names.get(sid),
        messages=messages,
        tokens_used=used,
        context_window=window if used is not None else None,
        window_estimated=False,
    )


def sessions() -> List[Session]:
    base = home() / "sessions"
    if not base.is_dir():
        return []
    names = thread_names()
    found = []
    for rollout in base.rglob("rollout-*.jsonl"):
        s = cached(rollout, lambda p: load(p, {}))
        if s:
            # Names change without touching the rollout, so apply them fresh.
            s.name = names.get(s.session_id)
            found.append(s)
    return found


def conversation(path: str, session_id: str) -> List[Tuple[str, str]]:
    out = []
    for obj in _lines(Path(path)):
        msg = _message(obj)
        if msg:
            out.append(("You" if msg[0] == "user" else LABEL, msg[1]))
    return out
