#!/usr/bin/env python3
"""
All Sessions Atlas: list every Claude Code, Codex and OpenCode session on
this machine in one flat, alphabetical list.

Usage:
  all_sessions.py                      plain-text list, A-Z, letter-grouped
  all_sessions.py --agent=codex,claude only these agents
  all_sessions.py --sort-by=date       most recent first (name | date | project)
  all_sessions.py --json               machine-readable list
  all_sessions.py --tsv [--grouped]    rows for bin/all-sessions
  all_sessions.py --live               only sessions running now (needs cctop)
  all_sessions.py --agents             agents with sessions here, and their counts
  all_sessions.py --info AGENT ID PATH [WHEN] [CWD]
  all_sessions.py --conversation AGENT ID PATH
  all_sessions.py --handoff AGENT ID PATH CWD TARGET   prompt that carries a
                                       session's recent conversation to TARGET
  all_sessions.py --name-new AGENT CWD NAME   name the session AGENT is about to start in CWD
  all_sessions.py --rename AGENT ID NAME [PATH]   rename without opening the session
                                      (Claude Code: in its transcript at PATH; others: Atlas keeps it)
  all_sessions.py --installed-line     one line naming the agent programs installed
  all_sessions.py --installed          those programs with versions and custom agents
  all_sessions.py --version
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from atlas import __version__, installed, live  # noqa: E402
from atlas.adapters import ADAPTERS, codex  # noqa: E402
from atlas.core import Session, assign_project, short_tokens  # noqa: E402
from atlas import names  # noqa: E402

DIVIDER_MARK = "§"
MAX_MESSAGES = 20
MAX_CHARS_PER_MSG = 300

NO_COLOR = bool(os.environ.get("NO_COLOR"))
ACCENT = "" if NO_COLOR else "\033[1;38;2;154;165;177m"
RESET = "" if NO_COLOR else "\033[0m"
PROGRAM = "" if NO_COLOR else "\033[38;2;154;165;177m"  # Atlas silver gray, #9aa5b1
MUTED = "" if NO_COLOR else "\033[38;2;112;118;126m"  # dimmer grey, below the accent
BADGE_COLORS = {
    "claude": "\033[38;2;217;119;87m",
    "codex": "\033[38;2;16;163;127m",
    "opencode": "\033[38;2;110;140;255m",
}


def badge(agent: str) -> str:
    label = ADAPTERS[agent].LABEL if agent in ADAPTERS else agent
    if NO_COLOR:
        return f"[{label}]"
    return f"{BADGE_COLORS.get(agent, '')}[{label}]{RESET}"


def gather(agents: Optional[List[str]] = None) -> List[Session]:
    found = []
    running = live.sessions()
    for key, adapter in ADAPTERS.items():
        if agents and key not in agents:
            continue
        for s in adapter.sessions():
            assign_project(s)
            now = running.get((s.agent, s.session_id))
            if now:
                s.live = {"status": now.status, "marker": now.marker, "pid": now.pid,
                          "terminal": now.terminal, "bundle_id": now.bundle_id, "branch": now.branch}
            found.append(s)
    names.apply(found)
    return found


def sort_sessions(sessions: List[Session], sort_by: str) -> List[Session]:
    if sort_by == "date":
        return sorted(sessions, key=lambda s: s.mtime, reverse=True)
    if sort_by == "project":
        return sorted(sessions, key=lambda s: (s.project_name.lower(), -s.mtime))
    return sorted(sessions, key=lambda s: (s.display.lower(), -s.mtime))


def letter_of(text: str) -> str:
    letter = text[:1].upper() if text else "#"
    return letter if letter.isalpha() else "#"


def when(s: Session) -> str:
    return datetime.fromtimestamp(s.mtime).strftime("%Y-%m-%d %H:%M")


def row_text(s: Session, name: str) -> str:
    """What a row shows: "Project: Test | ◐ waiting | Current Agent: Claude".
    The status part only appears while the session is running (via cctop)."""
    parts = [name]  # the terminal's own text colour
    if s.live:
        parts.append(f"{PROGRAM}{s.live['marker']}{RESET}")
    label = ADAPTERS[s.agent].LABEL if s.agent in ADAPTERS else s.agent
    # Title in the normal text colour, "Current Agent:" in a soft grey, the
    # agent in its own colour. (Bright white beside the accent was hard on the eyes.)
    color = "" if NO_COLOR else BADGE_COLORS.get(s.agent, "")
    parts.append(f"{MUTED}Current Agent:{RESET} {color}{label}{RESET}")
    return " | ".join(parts)


def tokens_suffix(s: Session) -> str:
    if s.tokens_used is None or not s.context_window:
        return ""
    approx = "~" if s.window_estimated else ""
    return f"  [{short_tokens(s.tokens_used)}/{approx}{short_tokens(s.context_window)}]"


def clean(text: str) -> str:
    return (text or "").replace("\t", " ").replace("\n", " ")


def print_tsv(sessions: List[Session], grouped: bool) -> None:
    """Columns: date | project | cwd | session_id | agent | path | display |
    live status | terminal app bundle id (the last two empty unless running).
    Grouped output adds a "§ <letter>" divider row before each new letter."""
    current = None
    for s in sessions:
        display = clean(s.display)
        if grouped:
            letter = letter_of(display)
            if letter != current:
                current = letter
                print(f"\t\t\t\t\t\t{ACCENT}{DIVIDER_MARK} {letter}{RESET}\t\t")
        row = row_text(s, display)
        status = s.live["status"] if s.live else ""
        bundle = s.live["bundle_id"] if s.live else ""
        print("\t".join([when(s), clean(s.project_name), s.cwd, s.session_id, s.agent, s.path, row,
                         clean(status), clean(bundle)]))


def print_human(sessions: List[Session], sort_by: str) -> None:
    if not sessions:
        print("No sessions found for Claude Code, Codex or OpenCode on this machine.")
        return
    counts = {}
    for s in sessions:
        counts[s.agent] = counts.get(s.agent, 0) + 1
    summary = ", ".join(f"{a.LABEL} {counts[k]}" for k, a in ADAPTERS.items() if k in counts)
    order = {"date": "most recent first", "project": "by project"}.get(sort_by, "alphabetically by name")
    running = sum(1 for s in sessions if s.live)
    live_note = f", {running} running now" if running else ""
    print(f"{len(sessions)} session(s) ({summary}{live_note}), sorted {order}.")
    current = None
    for s in sessions:
        if sort_by == "name":
            letter = letter_of(s.display)
            if letter != current:
                current = letter
                print(f"\n{ACCENT}{DIVIDER_MARK} {letter}{RESET}")
        elif sort_by == "project" and s.project_name != current:
            current = s.project_name
            print(f"\n{ACCENT}{current}{RESET}")
        print(f"  [{when(s)}] {s.session_id[:8]}  ({s.project_name})  {row_text(s, s.display)}")


def print_json(sessions: List[Session]) -> None:
    rows = []
    for s in sessions:
        row = dict(s.__dict__)
        row["display"] = s.display
        row["last_active"] = datetime.fromtimestamp(s.mtime).isoformat(timespec="seconds")
        rows.append(row)
    print(json.dumps(rows, indent=2, ensure_ascii=False))


def find(agent: str, session_id: str, path: str) -> Optional[Session]:
    adapter = ADAPTERS.get(agent)
    if adapter is None:
        return None
    if agent == "claude":
        return adapter.load(Path(path))
    if agent == "codex":
        return adapter.load(Path(path), codex.thread_names())
    return next((s for s in adapter.sessions() if s.session_id == session_id), None)


def print_info(agent: str, session_id: str, path: str, last_active: str, cwd: str) -> None:
    label = ADAPTERS[agent].LABEL if agent in ADAPTERS else agent
    print(f"Agent: {colored_label(agent, label)}")
    if last_active:
        print(f"Last active: {last_active}")
    if cwd:
        print(f"Location: {cwd}")
    now = live.lookup(agent, session_id)
    if now:
        where = f" in {now.terminal}" if now.terminal else ""
        extra = f", branch {now.branch}" if now.branch else ""
        print(f"Running now: {now.marker}{where} (pid {now.pid}{extra}), via cctop")
    s = find(agent, session_id, path)
    if s and s.agent_detail:
        print(f"Ran with: {s.agent_detail}")
    if s and s.tokens_used is not None and s.context_window:
        left = max(s.context_window - s.tokens_used, 0)
        if not s.window_estimated:
            note = ""
        elif s.context_window > 200_000:
            note = " (extended context)"
        else:
            note = " (standard window; extended context may allow more)"
        print(f"Context: {s.tokens_used:,} used / {left:,} left of {s.context_window:,}{note}")
    print(f"session_id: {session_id}")


def print_conversation(agent: str, session_id: str, path: str) -> None:
    adapter = ADAPTERS.get(agent)
    turns = adapter.conversation(path, session_id) if adapter else []
    divider = f"{ACCENT}{'─' * 40}{RESET}"
    if not turns:
        print("(no conversation content found)")
        return
    for i, (who, text) in enumerate(turns):
        if i >= MAX_MESSAGES:
            print("... (truncated, showing the first messages only)")
            break
        # The agent's replies are labelled in its colour, yours in Atlas grey.
        tag = f"{PROGRAM}[{who}]{RESET}" if who == "You" else colored_label(agent, f"[{who}]")
        print(f"{tag} {text[:MAX_CHARS_PER_MSG]}")
        print(divider)


def colored_label(cli: str, label: str) -> str:
    color = "" if NO_COLOR else BADGE_COLORS.get(cli, MUTED)
    return f"{color}{label}{RESET}"


def print_installed_line() -> None:
    progs = installed.programs()
    if not progs:
        print("No agent programs found on PATH")
        return
    labels = " · ".join(colored_label(p["cli"], p["label"]) for p in progs)
    print(f"{MUTED}Agents installed:{RESET} {labels}")


def print_installed() -> None:
    progs = installed.programs()
    if not progs:
        print("No coding-agent programs were found on your PATH.")
        return
    print(f"{len(progs)} agent program(s) installed\n")
    for p in progs:
        ver = installed.version(p["cli"])
        ver_text = f" {ver}" if ver else ""
        print(f"{colored_label(p['cli'], p['label'])}{ver_text}   {MUTED}{p['path']}{RESET}")
        if not p["sessions"]:
            print(f"  {MUTED}Sessions not listed yet: All Sessions Atlas can't read this agent's sessions.{RESET}")
        agents = installed.custom_agents(p["cli"])
        if agents is None:
            print(f"  {MUTED}No custom agents in this program.{RESET}")
        elif agents:
            print(f"  Agents: {', '.join(agents)}")
        else:
            print(f"  {MUTED}No custom agents set up yet.{RESET}")
        print()


HANDOFF_BUDGET = 12_000      # characters of conversation carried over
HANDOFF_MAX_PER_MSG = 2_000


def handoff_prompt(agent: str, session_id: str, path: str, cwd: str, target: str) -> str:
    """The opening prompt for a new session in TARGET that continues SESSION.
    Agents can't resume each other's sessions, so the newest messages
    (oldest first, long ones shortened) travel as context instead."""
    source = ADAPTERS[agent].LABEL if agent in ADAPTERS else agent
    adapter = ADAPTERS.get(agent)
    turns = adapter.conversation(path, session_id) if adapter else []
    s = find(agent, session_id, path)
    picked, used = [], 0
    for who, text in reversed(turns):
        if len(text) > HANDOFF_MAX_PER_MSG:
            text = text[:HANDOFF_MAX_PER_MSG] + " […]"
        line = f"[{who}] {text}"
        if picked and used + len(line) > HANDOFF_BUDGET:
            break
        picked.append(line)
        used += len(line)
    picked.reverse()
    named = f' named "{s.display}"' if s and s.display else ""
    where = f" in {cwd}" if cwd else ""
    if agent == "opencode":
        origin = f"OpenCode session {session_id} (in {path})"
    else:
        origin = f"{path} (session {session_id})"
    if picked:
        scope = "all of it" if len(picked) == len(turns) else f"the last {len(picked)} of {len(turns)} messages"
        body = (
            f"Here is {scope}, oldest first, with long messages shortened:\n\n"
            "<previous-conversation>\n" + "\n\n".join(picked) + "\n</previous-conversation>\n\n"
        )
    else:
        body = "That conversation had no readable messages.\n\n"
    return (
        f"I'm continuing work that started in a {source} session{named}{where}. "
        f"{source} sessions can't be resumed here, so I'm handing it over. {body}"
        f"The full original transcript is at {origin}. "
        "Use it to pick up the context: what we were doing, what was decided and what was left. "
        "Reply with a short summary of where things stand and the next step, then wait for my instructions."
    )


def arg_value(prefix: str) -> Optional[str]:
    for arg in sys.argv[1:]:
        if arg.startswith(prefix):
            return arg[len(prefix):]
    return None


def positional_after(flag: str) -> List[str]:
    i = sys.argv.index(flag)
    return sys.argv[i + 1:] + [""] * 5


def main() -> None:
    argv = sys.argv[1:]
    if "-h" in argv or "--help" in argv:
        print(__doc__.strip())
        return
    if "--version" in argv:
        print(f"All Sessions Atlas {__version__}")
        return
    if "--conversation" in argv:
        agent, sid, path = positional_after("--conversation")[:3]
        if not agent or not path:
            print("Select a session to see its conversation.")
            return
        print_conversation(agent, sid, path)
        return
    if "--name-new" in argv:
        agent, cwd, name = positional_after("--name-new")[:3]
        if agent and name:
            names.remember_new(agent, cwd, name)
        return
    if "--rename" in argv:
        agent, sid, name, path = positional_after("--rename")[:4]
        if agent and sid and name:
            try:
                names.rename(agent, sid, name, path)
            except OSError as e:
                sys.exit(f"Couldn't rename: {e}")
        return
    if "--installed-line" in argv:
        print_installed_line()
        return
    if "--installed" in argv:
        print_installed()
        return
    if "--handoff" in argv:
        agent, sid, path, cwd, target = positional_after("--handoff")[:5]
        print(handoff_prompt(agent, sid, path, cwd, target))
        return
    if "--info" in argv:
        agent, sid, path, last_active, cwd = positional_after("--info")[:5]
        print_info(agent, sid, path, last_active, cwd)
        return

    agent_arg = arg_value("--agent=")
    agents = [a.strip() for a in agent_arg.split(",") if a.strip()] if agent_arg else None
    if agents:
        unknown = [a for a in agents if a not in ADAPTERS]
        if unknown:
            print(f"Unknown agent(s): {', '.join(unknown)}. Known: {', '.join(ADAPTERS)}", file=sys.stderr)
            sys.exit(2)

    sessions = gather(agents)
    if "--live" in argv:
        sessions = [s for s in sessions if s.live]

    if "--agents" in argv:
        counts = {}
        for s in sessions:
            counts[s.agent] = counts.get(s.agent, 0) + 1
        for key, adapter in ADAPTERS.items():
            if counts.get(key):
                print(f"{key}\t{adapter.LABEL}\t{counts[key]}")
        return

    sort_by = arg_value("--sort-by=") or "name"
    if sort_by not in ("name", "date", "project"):
        sort_by = "name"
    sessions = sort_sessions(sessions, sort_by)

    if "--tsv" in argv:
        print_tsv(sessions, grouped="--grouped" in argv)
    elif "--json" in argv:
        print_json(sessions)
    else:
        print_human(sessions, sort_by)


if __name__ == "__main__":
    main()
