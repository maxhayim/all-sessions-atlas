# Security Policy

## Scope

All Sessions Atlas reads session files that coding agents already keep on
your machine:

- Claude Code: `~/.claude/projects/` (read only)
- Codex: `$CODEX_HOME/sessions/` and `session_index.jsonl` (read only)
- OpenCode: `~/.local/share/opencode/opencode.db`, opened read-only. The
  tool queries only the session tables. That database also holds account
  tables, which the tool never reads.

- cctop, if installed: `~/.cctop/sessions/*.json` (read only), for live status

Listing makes no network requests, sends no session data anywhere and needs
no credentials. A summary cache of names, previews and token counts is kept
at `~/.cache/all-sessions-atlas/` with owner-only permissions
(`ATLAS_NO_CACHE=1` turns it off).

Every action that changes or resumes a session runs the agent's own CLI,
under your account, exactly as if you had typed it:

| Agent | Open | Rename | Delete |
|---|---|---|---|
| Claude Code | `claude --resume <id>` | `claude --resume <id> "/rename …"` | removes the transcript file |
| Codex | `codex resume <id>` | — | `codex delete <id>` |
| OpenCode | `opencode --session <id>` | — | `opencode session delete <id>` |

Delete always asks for confirmation first.

**Continue in…** is the one feature that moves conversation text between
vendors. It reads the newest part of a session (about 12,000 characters)
and passes it as the opening prompt of a new session in the agent you pick,
which sends it to that agent's model. Atlas asks before doing this. The
prompt is written to a private temporary file (`mktemp`, owner-only) and
deleted as soon as the agent starts.

**Tabs** (the workspace) start tmux on its own socket (`atlas`) with
`share/atlas-tmux.conf`, and never reads your `~/.tmux.conf`. "Show its terminal" runs
`open -b <bundle id>` with the terminal app id cctop recorded.

## Reporting a Vulnerability

If you find a security issue (for example, a way this tool could leak
session contents, run unintended commands or act outside its scope), please
open a GitHub issue or contact the maintainer directly rather than
disclosing it publicly first.

## Known considerations

- `bin/all-sessions` changes into, and passes ids to, values read from your
  own local session files. Paths are quoted and never evaluated, but the
  data is only as trustworthy as those files.
- The fzf preview pane runs one `python3` call per highlighted session.
