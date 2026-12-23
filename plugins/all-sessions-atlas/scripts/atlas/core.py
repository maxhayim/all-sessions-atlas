"""Shared pieces: the Session record, project identity and small helpers.

Every adapter turns one agent's local storage into a list of Session
records, so the list, the browser and the preview never need to know
which agent a session came from.
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

PREVIEW_CHARS = 100
NO_PREVIEW = "(no preview available)"


@dataclass
class Session:
    agent: str              # adapter key: "claude", "codex", "opencode"
    session_id: str
    path: str               # transcript file, or the database holding it
    cwd: str                # working directory the session ran in
    mtime: float            # last activity, seconds since the epoch
    preview: str = NO_PREVIEW
    name: Optional[str] = None      # the agent's own title, if it has one
    messages: int = 0
    tokens_used: Optional[int] = None
    context_window: Optional[int] = None
    window_estimated: bool = False  # True when the window is a guess
    project_name: str = field(default="")
    agent_detail: Optional[str] = None  # e.g. OpenCode's agent and model
    live: Optional[dict] = None     # from cctop when running now; never cached
    created: float = 0.0            # when the session began, if known

    @property
    def display(self) -> str:
        return self.name or self.preview


_repo_cache: Dict[str, Tuple[str, bool]] = {}


def _git(path: str, *args: str) -> str:
    try:
        result = subprocess.run(["git", "-C", path, *args],
                                capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def _url_name(url: str) -> str:
    url = url.strip().rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    return url.rsplit("/", 1)[-1].rsplit(":", 1)[-1]


def repo_name(path: str) -> Tuple[str, bool]:
    """The project's real identity, so every session in one repo groups
    together: its git remote's repo name (origin first, else any remote, as
    in a fork whose remotes are "fork" and "upstream"), else the repo's own
    folder (its parent when the checkout sits in a folder called "Repo").
    Not a git repo: the folder name, and the flag is False."""
    if path in _repo_cache:
        return _repo_cache[path]
    name, is_repo = None, False
    if path and os.path.isdir(path):
        remotes = {}
        for line in _git(path, "config", "--get-regexp", r"^remote\..*\.url$").splitlines():
            key, _, url = line.partition(" ")
            remotes[key[len("remote."):-len(".url")]] = url
        for remote in ("origin", *sorted(remotes)):
            if remote in remotes and _url_name(remotes[remote]):
                name, is_repo = _url_name(remotes[remote]), True
                break
        if not name:
            top = _git(path, "rev-parse", "--show-toplevel")
            if top:
                is_repo = True
                name = os.path.basename(top)
                if name.lower() == "repo":
                    name = os.path.basename(os.path.dirname(top)) or name
    if not name:
        name = os.path.basename((path or "").rstrip("/")) or path or "?"
    _repo_cache[path] = (name, is_repo)
    return _repo_cache[path]


def assign_project(session: Session) -> None:
    """Sessions in a git repo group under its repo name. A session with no
    repo behind it is not part of any project, so it stands on its own
    rather than being lumped into a generic folder bucket."""
    name, is_repo = repo_name(session.cwd)
    if is_repo:
        session.project_name = name
    else:
        raw = session.display
        session.project_name = raw if len(raw) <= 60 else raw[:59] + "…"


def one_line(text: str, limit: int = PREVIEW_CHARS) -> str:
    text = " ".join((text or "").split())
    return text[:limit]


def short_tokens(n: int) -> str:
    """71784 -> '72K', 1000000 -> '1M'."""
    if n >= 1_000_000 and n % 1_000_000 == 0:
        return f"{n // 1_000_000}M"
    if n >= 1000:
        return f"{round(n / 1000)}K"
    return str(n)


def env_path(var: str, default: str) -> str:
    return os.environ.get(var) or default
