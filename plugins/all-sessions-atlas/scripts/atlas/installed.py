"""Which coding-agent programs are installed, and the custom agents set up
inside them.

Programs are found on PATH (no program is run for that). Versions and
OpenCode's agent list need the program itself, so they are only read for
the detail view, never for the list.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from .adapters import ADAPTERS

# Agent CLIs worth naming. Those with an adapter have their sessions listed;
# the rest are shown as installed only.
KNOWN = [
    ("claude", "Claude Code"),
    ("codex", "Codex"),
    ("opencode", "OpenCode"),
    ("gemini", "Gemini CLI"),
    ("copilot", "GitHub Copilot CLI"),
    ("cursor-agent", "Cursor Agent"),
    ("aider", "Aider"),
    ("goose", "Goose"),
    ("amp", "Amp"),
    ("qwen", "Qwen Code"),
    ("crush", "Crush"),
    ("droid", "Factory Droid"),
    ("kiro-cli", "Kiro CLI"),
]


def programs() -> List[Dict[str, object]]:
    found = []
    for cli, label in KNOWN:
        path = shutil.which(cli)
        if path:
            found.append({"cli": cli, "label": label, "path": path, "sessions": cli in ADAPTERS})
    return found


def version(cli: str) -> Optional[str]:
    try:
        out = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    line = (out.stdout or out.stderr).strip().splitlines()
    if not line:
        return None
    match = re.search(r"\d+(\.\d+)+", line[0])
    return match.group(0) if match else line[0][:40]


def _frontmatter_name(path: Path) -> str:
    try:
        with path.open("r", errors="ignore") as f:
            head = f.read(2000)
    except OSError:
        return path.stem
    m = re.search(r"^name:\s*(.+)$", head, re.MULTILINE)
    return m.group(1).strip().strip("\"'") if m else path.stem


def claude_agents() -> List[str]:
    """Custom subagents: your own (~/.claude/agents) and those that come
    with installed plugins. Claude Code's built-in subagents aren't listed."""
    home = Path(os.environ.get("ATLAS_CLAUDE_HOME") or (Path.home() / ".claude"))
    names = []
    for md in sorted((home / "agents").glob("*.md")):
        names.append(_frontmatter_name(md))
    try:
        data = json.loads((home / "plugins" / "installed_plugins.json").read_text())
    except (OSError, ValueError):
        data = {}
    plugins = data.get("plugins", {}) if isinstance(data, dict) else {}
    for key, entries in plugins.items():
        entry = entries[0] if isinstance(entries, list) and entries else entries
        install = entry.get("installPath") if isinstance(entry, dict) else None
        if not install:
            continue
        plugin = key.split("@", 1)[0]
        for md in sorted(Path(install, "agents").glob("*.md")):
            names.append(f"{_frontmatter_name(md)} (plugin {plugin})")
    return names


def opencode_agents() -> List[str]:
    """OpenCode's own list, built-in and custom, without hidden helpers."""
    try:
        out = subprocess.run(["opencode", "debug", "agents"], capture_output=True, text=True, timeout=15)
        agents = json.loads(out.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    names = []
    for a in agents if isinstance(agents, list) else []:
        if not isinstance(a, dict) or a.get("hidden"):
            continue
        name = a.get("name") or a.get("id")
        if name:
            kind = " (subagent)" if a.get("mode") == "subagent" else ""
            names.append(f"{name}{kind}")
    return names


def custom_agents(cli: str) -> Optional[List[str]]:
    """None when the program has no notion of custom agents."""
    if cli == "claude":
        return claude_agents()
    if cli == "opencode":
        return opencode_agents()
    return None
