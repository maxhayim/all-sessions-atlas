"""Claude Code: one JSONL transcript per session in
~/.claude/projects/<encoded-path>/<session-id>.jsonl"""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from ..cache import cached
from ..core import NO_PREVIEW, Session, env_path, one_line

KEY = "claude"
LABEL = "Claude"
CLI = "claude"

# Claude's standard context window. Some models offer a larger extended
# window; nothing local says which applies, so this is a labelled estimate.
STANDARD_CONTEXT_WINDOW = 200_000
# A session past the standard window must be using extended context.
EXTENDED_CONTEXT_WINDOW = 1_000_000

NOISE_PREFIXES = ("<local-command-", "<command-", "No response requested")


def root() -> Path:
    return Path(env_path("ATLAS_CLAUDE_DIR", str(Path.home() / ".claude" / "projects")))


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


def _parse(raw: str) -> Optional[dict]:
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                parts.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                parts.append(f"[used tool: {block.get('name', '?')}]")
        return " ".join(parts)
    return ""


def _decode_dir(dirname: str) -> str:
    # Lossy (both "/" and " " become "-"); only a fallback for transcripts
    # that carry no "cwd" field.
    return "/" + dirname[1:].replace("-", "/") if dirname.startswith("-") else dirname.replace("-", "/")


def load(path: Path, fallback_cwd: str = "") -> Optional[Session]:
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    cwd = None
    name = None
    preview = None
    messages = 0
    used = None
    recent_usage: deque = deque(maxlen=50)
    # Transcripts run to hundreds of MB, so each line is only parsed when a
    # cheap substring test says it can matter (checked against full parsing).
    try:
        f = path.open("r", errors="ignore")
    except OSError:
        return None
    with f:
        for raw in f:
            is_user = '"role":"user"' in raw
            is_assistant = not is_user and '"role":"assistant"' in raw
            if is_user or is_assistant:
                messages += 1
            wanted = (
                (cwd is None and '"cwd"' in raw)
                or '"agent-name"' in raw
                or '"custom-title"' in raw
                or (is_user and preview is None)
            )
            if is_assistant and '"usage"' in raw:
                recent_usage.append(raw)
            if not wanted:
                continue
            obj = _parse(raw)
            if obj is None:
                continue
            if cwd is None and obj.get("cwd"):
                cwd = obj["cwd"]
            if obj.get("type") == "agent-name" and obj.get("agentName"):
                name = obj["agentName"]  # set by /rename or --name; the last one wins
            elif obj.get("type") == "custom-title" and obj.get("customTitle"):
                name = obj["customTitle"]
            msg = obj.get("message") or {}
            if is_user and preview is None and msg.get("role") == "user":
                text = one_line(_text(msg.get("content")))
                if text and not text.startswith(NOISE_PREFIXES):
                    preview = text
    # The newest non-zero usage block (synthetic turns can report zeros).
    for raw in reversed(recent_usage):
        usage = ((_parse(raw) or {}).get("message") or {}).get("usage")
        if not isinstance(usage, dict):
            continue
        total = (
            (usage.get("input_tokens") or 0)
            + (usage.get("cache_read_input_tokens") or 0)
            + (usage.get("cache_creation_input_tokens") or 0)
        )
        if total:
            used = total
            break
    return Session(
        agent=KEY,
        session_id=path.stem,
        path=str(path),
        cwd=cwd or fallback_cwd,
        mtime=mtime,
        preview=preview or NO_PREVIEW,
        name=name,
        messages=messages,
        tokens_used=used,
        context_window=(
            None if used is None
            else EXTENDED_CONTEXT_WINDOW if used > STANDARD_CONTEXT_WINDOW
            else STANDARD_CONTEXT_WINDOW
        ),
        window_estimated=True,
    )


def sessions() -> List[Session]:
    base = root()
    if not base.is_dir():
        return []
    found = []
    for project_dir in base.iterdir():
        if not project_dir.is_dir():
            continue
        # Only top-level *.jsonl: sub-agent logs live deeper, in
        # <session>/subagents/, and are not resumable sessions.
        for jsonl in project_dir.glob("*.jsonl"):
            s = cached(jsonl, lambda p, d=project_dir.name: load(p, _decode_dir(d)))
            if s:
                found.append(s)
    return found


def conversation(path: str, session_id: str) -> List[Tuple[str, str]]:
    out = []
    for obj in _lines(Path(path)):
        msg = obj.get("message") or {}
        role = msg.get("role")
        if role not in ("user", "assistant"):
            continue
        text = " ".join(_text(msg.get("content")).split())
        if not text or text.startswith(NOISE_PREFIXES):
            continue
        out.append(("You" if role == "user" else LABEL, text))
    return out
