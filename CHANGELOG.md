# Changelog

## Unreleased

- Every new session must be named: Start New Session and Continue in… ask
  for a name (required; Esc cancels). Claude Code gets `--name`; for Codex
  and OpenCode Atlas keeps the name and gives it to the new session.
- Rename from the list for every agent, without opening the session.
  Claude Code: the same name records `/rename` writes; Codex and OpenCode:
  kept by Atlas. Claude's `custom-title` records are read as names too.
- A later `/rename` inside Codex or OpenCode wins over the name Atlas kept;
  their automatic first name does not.
- Each terminal tab is its own workspace: every `all-sessions` launch gets
  its own list and session tabs, so tabs in one terminal tab never switch
  another. Closing the terminal tab ends its workspace. Esc quits (asking
  first if session tabs are open). Typed inside a session tab,
  `all-sessions` switches to that workspace's list.
- Tabs show the session's name only (their colour shows the agent); the
  list's tab is "All Sessions". The terminal's own tab title is that name
  and " | ASA", e.g. "Fix login test | ASA".

## 0.1.0 (2026-12-21)

First version: the successor to Claude Code Sessions Viewer v3.0.0, for every
coding agent rather than Claude Code alone.

- One flat, alphabetical, letter-grouped list of Claude Code, Codex and
  OpenCode sessions. Rows read "name | status | Current Agent: X".
- `bin/all-sessions`: fzf browser with an agent filter, A-Z or newest-first
  sort, session info, context usage, a conversation preview and
  Open/Rename/Delete through each agent's own CLI. Compact layout for small
  terminals.
- `/atlas` command for Claude Code (plugin `all-sessions-atlas`).
- Plain-text, TSV and JSON output from `all_sessions.py`.
- Live status from cctop: working/waiting/idle markers, a Running-now
  filter (`--live`, `--agent=live`), where each session is running, Show
  its terminal, and a warning before opening a running session twice.
- Tabs (whenever tmux is installed; `--no-workspace` turns them off):
  sessions open as tabs in one tmux window on its own server; F1 returns to the list; Switch Tab, leave and rejoin, Close
  Workspace. Reopening a session jumps to its existing tab.
- Continue in…: hand a session to another agent as a new session primed
  with its recent conversation (asks before sending).
- Inside a session the agent shows in its colour (info, menu title,
  conversation tags) and its workspace tab takes that colour too.
- Sessions group by any git remote (a fork with only "fork"/"upstream"
  remotes too), else by the repo's folder.
- Agents installed: a summary line under the logo and an "Agents
  Installed" view with versions and custom agents (Claude Code subagents,
  OpenCode agents).
- Summary cache keyed by file size and modification time.

Not carried over from Claude Code Sessions Viewer yet: Cloud Sessions and the
Homebrew formula.
