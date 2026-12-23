"""OpenCode: sessions live in a SQLite database,
$XDG_DATA_HOME/opencode/opencode.db (default ~/.local/share/opencode),
table session_v2, with messages in session_message / session_part.

The database is opened read-only. Only top-level, unarchived sessions are
listed (child sessions belong to their parent), matching
`opencode session list`. Older OpenCode releases that kept sessions as
JSON files are not read yet.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import List, Optional, Tuple

from ..core import NO_PREVIEW, Session, env_path, one_line

KEY = "opencode"
LABEL = "OpenCode"
CLI = "opencode"


def db_path() -> Path:
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(env_path("ATLAS_OPENCODE_DB", str(Path(data) / "opencode" / "opencode.db")))


def _connect() -> Optional[sqlite3.Connection]:
    path = db_path()
    if not path.is_file():
        return None
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
        con.execute("select 1 from session_v2 limit 1")
        return con
    except sqlite3.Error:
        return None


def _seconds(stamp) -> float:
    stamp = float(stamp or 0)
    return stamp / 1000 if stamp > 1e11 else stamp  # OpenCode stores milliseconds


def _columns(con, table) -> set:
    return {row[1] for row in con.execute(f"pragma table_info({table})")}


def _messages(con, session_id: str) -> List[Tuple[str, str]]:
    """(role, text) pairs in order. Roles come from the message's own data
    when present, else from its type column."""
    if not {"session_message", "session_part"} <= {
        r[0] for r in con.execute("select name from sqlite_master where type='table'")
    }:
        return []
    out = []
    rows = con.execute(
        "select id, type, data from session_message where session_id = ? order by seq",
        (session_id,),
    ).fetchall()
    for mid, mtype, data in rows:
        try:
            meta = json.loads(data) if data else {}
        except (json.JSONDecodeError, TypeError):
            meta = {}
        role = str((meta.get("role") if isinstance(meta, dict) else None) or mtype or "").lower()
        if "user" in role:
            role = "user"
        elif "assistant" in role:
            role = "assistant"
        else:
            continue
        texts = []
        for (pdata,) in con.execute(
            "select data from session_part where message_id = ? and type = 'text' order by ordinal",
            (mid,),
        ):
            try:
                part = json.loads(pdata)
            except (json.JSONDecodeError, TypeError):
                continue
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                texts.append(part["text"])
        if not texts and isinstance(meta, dict):
            for k in ("text", "content"):
                if isinstance(meta.get(k), str):
                    texts.append(meta[k])
        text = " ".join(" ".join(texts).split())
        if text:
            out.append((role, text))
    return out


def _model_name(model) -> Optional[str]:
    """A model may be text, a JSON string or a dict; dicts name it by
    provider and model id (key spellings vary between releases)."""
    if isinstance(model, str) and model.strip().startswith("{"):
        try:
            model = json.loads(model)
        except ValueError:
            return model
    if isinstance(model, dict):
        provider = model.get("providerID") or model.get("provider_id") or model.get("provider")
        name = (model.get("modelID") or model.get("model_id") or model.get("id")
                or model.get("name") or model.get("model"))
        if isinstance(provider, dict):
            provider = provider.get("id") or provider.get("name")
        bits = [str(b) for b in (provider, name) if isinstance(b, (str, int)) and str(b)]
        return "/".join(bits) or None
    return model if isinstance(model, str) and model else None


def _last_reply(con, session_id: str):
    """(agent, model) from the newest reply: OpenCode 2.x records them on
    each assistant message, not on the session row."""
    row = con.execute(
        "select data from session_message where session_id = ? and type = 'assistant' "
        "order by seq desc limit 1",
        (session_id,),
    ).fetchone()
    try:
        data = json.loads(row[0]) if row else {}
    except (ValueError, TypeError):
        data = {}
    if not isinstance(data, dict):
        return None, None
    return data.get("agent"), data.get("model")


def _detail(agent, model) -> Optional[str]:
    agent = agent if isinstance(agent, str) and agent else None
    model = _model_name(model)
    parts = []
    if agent:
        parts.append(f"agent {agent}")
    if model:
        parts.append(f"model {model}")
    return ", ".join(parts) or None


def sessions() -> List[Session]:
    con = _connect()
    if con is None:
        return []
    path = str(db_path())
    found = []
    try:
        cols = _columns(con, "session_v2")
        where = ["parent_id is null"]
        if "time_archived" in cols:
            where.append("time_archived is null")
        # Which OpenCode agent (build, plan, a custom one) and model ran it.
        agent_col = "agent" if "agent" in cols else "null"
        model_col = "model" if "model" in cols else "null"
        created_col = "time_created" if "time_created" in cols else "null"
        rows = con.execute(
            f"select id, directory, title, time_updated, {agent_col}, {model_col}, {created_col} from session_v2 where "
            + " and ".join(where)
        ).fetchall()
        for sid, directory, title, updated, oc_agent, model, created in rows:
            msgs = _messages(con, sid)
            first_user = next((t for r, t in msgs if r == "user"), None)
            if not oc_agent or not model:
                reply_agent, reply_model = _last_reply(con, sid)
                oc_agent = oc_agent or reply_agent
                model = model or reply_model
            found.append(Session(
                agent=KEY,
                session_id=sid,
                path=path,
                cwd=directory or "",
                mtime=_seconds(updated),
                created=_seconds(created) if created else 0.0,
                preview=one_line(first_user) if first_user else NO_PREVIEW,
                name=(title or "").strip() or None,
                messages=len(msgs),
                agent_detail=_detail(oc_agent, model),
            ))
    except sqlite3.Error:
        pass
    finally:
        con.close()
    return found


def conversation(path: str, session_id: str) -> List[Tuple[str, str]]:
    con = _connect()
    if con is None:
        return []
    try:
        return [("You" if r == "user" else LABEL, t) for r, t in _messages(con, session_id)]
    except sqlite3.Error:
        return []
    finally:
        con.close()
