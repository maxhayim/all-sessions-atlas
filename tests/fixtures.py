"""Synthetic session stores for Claude Code, Codex and OpenCode, shaped
like the real ones (field names checked against real files; content made up)."""
import json
import os
import sqlite3
from pathlib import Path


def _jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for row in rows:
            # Claude Code and Codex write compact JSON; the Claude adapter's
            # substring pre-filter relies on that.
            f.write(json.dumps(row, separators=(",", ":")) + "\n")


def _touch(path: Path, when: float) -> None:
    os.utime(path, (when, when))


def build(root: Path) -> dict:
    """Create all three stores under root; return env vars pointing at them."""
    claude = root / "claude" / "projects"
    proj = claude / "-tmp-alpha"
    _jsonl(proj / "11111111-aaaa-4aaa-8aaa-111111111111.jsonl", [
        {"type": "user", "cwd": "/tmp/alpha", "message": {"role": "user", "content": "<command-name>/clear</command-name>"}},
        {"type": "user", "cwd": "/tmp/alpha", "message": {"role": "user", "content": "Fix the login bug"}},
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "Looking now."}, {"type": "tool_use", "name": "Read"}],
                                           "usage": {"input_tokens": 10, "cache_read_input_tokens": 70000, "cache_creation_input_tokens": 1990}}},
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "(synthetic)"}],
                                           "usage": {"input_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}},
        {"type": "agent-name", "agentName": "login fix"},
    ])
    _touch(proj / "11111111-aaaa-4aaa-8aaa-111111111111.jsonl", 1_700_000_000)
    _jsonl(proj / "22222222-bbbb-4bbb-8bbb-222222222222.jsonl", [
        {"type": "user", "cwd": "/tmp/alpha", "message": {"role": "user", "content": [{"type": "text", "text": "Write\nthe docs"}]}},
    ])
    _touch(proj / "22222222-bbbb-4bbb-8bbb-222222222222.jsonl", 1_700_000_100)
    # A sub-agent log: must not be listed.
    _jsonl(proj / "22222222-bbbb-4bbb-8bbb-222222222222" / "subagents" / "agent-x.jsonl", [
        {"type": "user", "message": {"role": "user", "content": "sub-agent task"}},
    ])

    codex = root / "codex"
    cid = "019a0000-1111-7222-8333-444444444444"
    rollout = codex / "sessions" / "2026" / "12" / "01" / f"rollout-2026-12-01T10-00-00-{cid}.jsonl"
    _jsonl(rollout, [
        {"timestamp": "t", "type": "session_meta", "payload": {"id": cid, "session_id": cid, "cwd": "/tmp/beta", "git": {"branch": "main"}}},
        {"type": "response_item", "payload": {"type": "message", "role": "developer", "content": [{"type": "input_text", "text": "system stuff"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "# AGENTS.md instructions for /tmp/beta"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "<environment_context>x</environment_context>"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Add a dark mode"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Done, dark mode added."}]}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 17123}, "model_context_window": 258400}}},
    ])
    _touch(rollout, 1_700_000_200)
    archived = codex / "archived_sessions" / "rollout-2026-11-01T10-00-00-019a0000-0000-7000-8000-000000000000.jsonl"
    _jsonl(archived, [{"type": "session_meta", "payload": {"id": "archived", "cwd": "/tmp"}}])
    _jsonl(codex / "session_index.jsonl", [
        {"id": cid, "thread_name": "old name", "updated_at": "2026-12-01T10:00:00Z"},
        {"id": cid, "thread_name": "Dark mode", "updated_at": "2026-12-01T11:00:00Z"},
    ])

    db = root / "opencode" / "opencode.db"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(str(db))
    con.executescript("""
        create table session_v2 (id text primary key, project_id text not null, parent_id text,
            slug text not null, directory text not null, title text, version text not null,
            time_created integer not null, time_updated integer not null, time_archived integer,
            agent text, model text);
        create table session_message (id text primary key, session_id text not null, type text not null,
            seq integer not null, time_created integer not null, time_updated integer not null, data text not null);
        create table session_part (message_id text not null, session_id text not null, ordinal integer not null,
            type text not null, call_id text, time_created integer not null, time_updated integer not null,
            data text not null, primary key (message_id, ordinal));
    """)
    con.executemany("insert into session_v2 values (?,?,?,?,?,?,?,?,?,?,?,?)", [
        # As OpenCode 2.5 writes it: agent and model empty on the session row.
        ("ses_top", "p1", None, "brave-fox", "/tmp/gamma", "Refactor parser", "1", 1, 1_700_000_300_000, None,
         None, None),
        ("ses_child", "p1", "ses_top", "child", "/tmp/gamma", "child task", "1", 1, 1_700_000_301_000, None, "general", None),
        ("ses_old", "p1", None, "old", "/tmp/gamma", "Archived one", "1", 1, 1_700_000_302_000, 5, None, None),
    ])
    con.executemany("insert into session_message values (?,?,?,?,?,?,?)", [
        # Real 2.5 shapes: user text on the message itself; the reply carries
        # agent, model and content, with its text in session_part.
        ("m1", "ses_top", "user", 1, 1, 1, json.dumps({"time": {}, "text": "Split the parser module", "files": []})),
        ("m2", "ses_top", "assistant", 2, 1, 1, json.dumps({
            "time": {}, "agent": "build", "model": {"providerID": "ollama", "modelID": "qwen3"},
            "content": [{"type": "text"}], "finish": "stop", "cost": 0, "tokens": {}})),
        ("m3", "ses_top", "idle", 3, 1, 1, json.dumps({"time": {}, "outcome": "done"})),
    ])
    con.executemany("insert into session_part values (?,?,?,?,?,?,?,?)", [
        ("m2", "ses_top", 0, "text", None, 1, 1, json.dumps({"type": "text", "text": "Split into three files."})),
        ("m2", "ses_top", 1, "tool", "c1", 1, 1, json.dumps({"tool": "edit"})),
    ])
    con.commit()
    con.close()

    # cctop: one running record per state that must be told apart. The
    # "running" one uses the test process's parent pid, which is alive.
    cctop = root / "cctop"
    (cctop / "sessions").mkdir(parents=True)
    def rec(name, sid, source="cc", **extra):
        base = {"source": source, "session_id": sid, "harness_session_id": sid, "status": "waiting_input",
                "pid": os.getppid(), "hidden": False, "is_subagent": False, "branch": "main",
                "terminal": {"program": "Tabby", "bundle_id": "org.tabby", "tty": "/dev/ttys001"}}
        base.update(extra)
        (cctop / "sessions" / f"{name}.json").write_text(json.dumps(base))
    rec("live", "11111111-aaaa-4aaa-8aaa-111111111111", status="working")
    rec("ended", "22222222-bbbb-4bbb-8bbb-222222222222", ended_at="2026-12-21T10:00:00Z")
    rec("hidden", "019a0000-1111-7222-8333-444444444444", source="codex", hidden=True)
    rec("dead", "ses_top", source="opencode", pid=2**22 + 12345)
    (cctop / "sessions" / "broken.json").write_text("{not json")

    return {
        "ATLAS_CCTOP_DIR": str(cctop),
        "ATLAS_CLAUDE_DIR": str(claude),
        "ATLAS_CODEX_DIR": str(codex),
        "ATLAS_OPENCODE_DB": str(db),
        "ATLAS_CACHE_DIR": str(root / "cache"),
        "ATLAS_STATE_DIR": str(root / "state"),
        "NO_COLOR": "1",
    }
