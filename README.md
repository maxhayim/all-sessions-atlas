```
╭──────────────────────────────────────────╮
│                                          │
│    ▄▀█ █▀ ▄▀█                            │
│    █▀█ ▄█ █▀█   All Sessions Atlas       │
│                                          │
╰──────────────────────────────────────────╯
```

<p align="center">
  <strong>Every coding-agent session on your machine, in one list</strong>
</p>

<p align="center">
  <a href="https://www.python.org/">
    <img src="https://img.shields.io/badge/Python-3.9%2B-blue" alt="Python Version">
  </a>
  <a href="https://opensource.org/licenses/MIT">
    <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
  </a>
  <img src="https://img.shields.io/badge/Platform-macOS%20%7C%20Linux-lightgrey" alt="Platform">
  <img src="https://img.shields.io/badge/Version-0.1.0-blue" alt="Version">
</p>

<h1>All Sessions Atlas</h1>

<p>All Sessions Atlas lists every session you have started with <strong>Claude Code</strong>, <strong>Codex</strong> and <strong>OpenCode</strong> in one flat, alphabetical, letter-grouped list, across every project folder and git worktree. Pick one to see its info and conversation, then open, rename or delete it with that agent's own command. Every session gets a "Current Agent" in that agent's own colour, and sessions from the same git repo group under one project.</p>

<p><strong>Forked from <a href="https://github.com/maxhayim/claude-code-sessions-viewer">Claude Code Sessions Viewer</a></strong>, which covers Claude Code alone. All Sessions Atlas carries its list, menus and compact mode over to every agent.</p>

<p>Each agent has its own picker, and each one shows only that agent's sessions, often only those from the current folder. All Sessions Atlas reads the session files the agents already keep on your machine and puts them side by side.</p>

> **Unofficial, community-built project.** Not affiliated with, endorsed by or sponsored by Anthropic, OpenAI or the OpenCode project. It reads their local session files and runs your own `claude`, `codex` and `opencode` binaries.

> [!TIP]
> ## Launch it by typing in your terminal:
> ```bash
> all-sessions
> ```
> Then pick a session and its agent: Claude Code, Codex or OpenCode. See [Launch it in your terminal of choice](#launch-it-in-your-terminal-of-choice) to open it straight from Terminal, iTerm2, Tabby and others.

<h2>Screenshots</h2>

<p>Made-up example sessions, no real data.</p>

<p align="center"><img src="assets/screenshot-list.png" alt="The list: sessions from Claude Code, Codex and OpenCode, each with its Current Agent in that agent's colour, and the installed agents under the logo" width="900"></p>

<p align="center"><img src="assets/screenshot-session.png" alt="One session: its info, actions and conversation, with the agent shown in its colour" width="900"></p>

<h2>Supported Agents</h2>

| Agent | Where sessions are read from | Name shown | Context usage | Status |
|---|---|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | `/rename` title, else first prompt | last turn, of ~200K standard window | Checked against real sessions |
| Codex | `$CODEX_HOME/sessions/**/rollout-*.jsonl` + `session_index.jsonl` | thread name, else first prompt | last turn, of the model's window | Checked against real sessions |
| OpenCode | `~/.local/share/opencode/opencode.db` (read-only) | session title, else first prompt; agent and model in session info | not shown | Checked against a real session (OpenCode 2.5.1, CLI and desktop app) |

<h2>Live Status with cctop</h2>

<p>If you use <a href="https://github.com/st0012/cctop">cctop</a>, the menu-bar app that tracks running agent sessions, All Sessions Atlas reads its session files (<code>~/.cctop/sessions/</code>, read-only) and shows which sessions are running right now:</p>

- Each running session is marked `● working`, `◐ waiting` or `○ idle`
- **Filter → Running now** (or `--agent=live`, or `all_sessions.py --live`) lists just those
- Session info says where the session is running: terminal app, process id and branch
- **Show its terminal** brings that terminal app to the front. cctop has no interface for other tools to jump to the exact tab, so you pick the tab yourself
- **Open** on a running session asks before starting a second copy

<p>Records that cctop marks hidden, sub-agent or ended, or whose process is gone, are ignored. Without cctop nothing changes. Matching is checked against real Claude Code records; cctop doesn't document the values it uses for Codex and OpenCode, so live status for those two is unverified.</p>

Gemini CLI, GitHub Copilot CLI and others are planned. Each agent is one small adapter module (see [Contributing](CONTRIBUTING.md)).

<h2>Features</h2>

- One list of every session from every supported agent, grouped by letter (`§ A`, `§ B`, …). Each row reads like `Project: Test | ◐ waiting | Current Agent: Claude`; the status part appears only while the session is running
- Toggle between A-Z and most recent first; filter to one agent from inside the list or with `--agent=`
- Shows each session's real name: its title from the agent, else its first real prompt (instructions and environment blocks that agents inject are skipped)
- Live status (working, waiting, idle) for running sessions, from [cctop](https://github.com/st0012/cctop) if you have it
- Context usage in each session's info, for example `72,000 used / 128,000 left of 200,000` (Claude sessions past 200K count against the 1M extended window)
- Groups sessions by the project's **git remote name**, not its folder name, so a checkout in a folder called `Repo/` still shows its GitHub name
- Picking a session shows its agent, last activity, folder, context usage and a conversation preview, with **Open**, **Rename** and **Delete**
- **Continue in…** hands a session over to another agent: a new session there, in the same folder, primed with the recent conversation
- **Tabs**: every session you open gets its own tab in one window; F1 or a click on a tab switches between them and the list
- **Agents installed**: a line under the logo names every agent program on your Mac; **◎ Agents Installed** shows each one's version and the agents set up inside it (Claude Code custom subagents from `~/.claude/agents` and plugins; OpenCode's Build, Plan and custom agents). Gemini CLI, Copilot CLI, Cursor Agent, Aider, Goose, Amp and others are named if installed, even before their sessions can be listed
- **Start New Session** with any installed agent
- Compact layout for small terminals and SSH clients
- `/atlas` slash command for Claude Code, plus plain-text, TSV and JSON output for scripts
- Standard library Python only; a summary cache keeps the list quick when transcripts add up to gigabytes

<h2>Requirements</h2>

- macOS or Linux
- Python 3.9 or later
- [fzf](https://github.com/junegunn/fzf) for the visual browser (`brew install fzf`). It uses recent options such as `--footer`; tested with fzf 0.75
- At least one of `claude`, `codex` or `opencode`, for opening sessions
- [tmux](https://github.com/tmux/tmux) for tabs (`brew install tmux`); tested with tmux 3.7. Without it, opening a session replaces the list

<h2>Installation and Setup</h2>

```bash
git clone https://github.com/maxhayim/all-sessions-atlas.git
ln -s "$PWD/all-sessions-atlas/bin/all-sessions" /usr/local/bin/all-sessions
```

As a Claude Code plugin, for the `/atlas` command:

```
/plugin marketplace add maxhayim/all-sessions-atlas
/plugin install all-sessions-atlas@all-sessions-atlas
```

<h3>Launch it in your terminal of choice</h3>

It runs in any terminal: open a new window or tab, in any folder, and type `all-sessions`. To have a terminal open straight into it, give it a profile or launch command:

| Terminal | Open straight into it |
|---|---|
| Terminal (macOS) | Settings → Profiles → pick or duplicate a profile → Shell → Startup: **Run command** `all-sessions`, with **Run inside shell** ticked |
| iTerm2 | Settings → Profiles → General → Command: **Login Shell**, and **Send text at start** `all-sessions` |
| Tabby | Settings → Profiles & connections → New profile → Local terminal, Command `zsh` (or `bash`), Arguments `-lc` and `all-sessions` |
| WezTerm | `wezterm start -- zsh -lc all-sessions` |
| kitty | `kitty zsh -lc all-sessions` |
| Alacritty | `alacritty -e zsh -lc all-sessions` |
| GNOME Terminal | `gnome-terminal -- bash -lc all-sessions` |
| Any other | Run `all-sessions` once the shell opens, or set your terminal's start-up command to `zsh -lc all-sessions` |

Going through `zsh -lc` (or `bash -lc`) loads your usual `PATH`, so Homebrew's `fzf`, `python3` and the command itself are found. Run it in the terminal itself, not inside an agent: opening a session replaces the browser with that agent.

<h2>Usage</h2>

<h3>Visual browser</h3>

Run it from your terminal, not from inside an agent: opening a session replaces the browser with that agent.

```bash
all-sessions                 # everything, with a tab per session you open
all-sessions --agent=codex   # start filtered to one agent
all-sessions --agent=live    # only sessions running now (needs cctop)
all-sessions --compact       # force the narrow layout
all-sessions --no-workspace  # no tabs: opening a session replaces the list
```

Type to search. Enter or double-click picks a row. Esc goes back.

<h3>Switching between agents</h3>

Everything stays in one window:

- The list stays in the first tab. Opening a session gives it a tab of its own, named after the agent and session. If it is already open, you jump to its tab instead.
- **F1** from any tab returns to the list. Click a tab at the top, or use **⧉ Switch Tab**, to go straight to one.
- **Each terminal tab is its own workspace.** Run `all-sessions` in two Tabby (or iTerm2, Terminal…) tabs and each gets its own list and session tabs; switching in one never touches the other. Closing that terminal tab ends its workspace and the agents opened in it, like any terminal tab.
- **Esc** in the list quits. If session tabs are still open it asks first; **⏻ Close Workspace** does the same.
- It runs on its own tmux server, so it doesn't touch your other tmux sessions or `~/.tmux.conf`.

**Continue in…** moves work from one agent to another. Pick a session, then **Continue in…**, then the agent to continue in. An agent can't resume another agent's session, so Atlas starts a new session in the same folder. Its first prompt carries the newest part of the conversation (about 12,000 characters, long messages shortened) and the path to the full transcript, and asks the agent to summarise where things stand. Atlas asks before sending, because the conversation goes to the other agent's model. The new session opens in its own tab, next to the original.

<h3>Plain list</h3>

```bash
python3 plugins/all-sessions-atlas/scripts/all_sessions.py                   # A-Z
python3 plugins/all-sessions-atlas/scripts/all_sessions.py --sort-by=date    # newest first
python3 plugins/all-sessions-atlas/scripts/all_sessions.py --sort-by=project # by project
python3 plugins/all-sessions-atlas/scripts/all_sessions.py --agent=claude,codex --json
```

Inside Claude Code: `/atlas`, `/atlas codex` or `/atlas --sort-by=date`.

<h3>Settings</h3>

| Variable | Effect |
|---|---|
| `ATLAS_CLAUDE_DIR` | Claude Code projects folder (default `~/.claude/projects`) |
| `ATLAS_CODEX_DIR` | Codex home (default `$CODEX_HOME` or `~/.codex`); also passed to `codex` as `CODEX_HOME` |
| `ATLAS_OPENCODE_DB` | OpenCode database (default `$XDG_DATA_HOME/opencode/opencode.db`) |
| `ATLAS_STATE_DIR` | Where Atlas keeps the names it gives Codex and OpenCode sessions (default `~/.local/state/all-sessions-atlas`) |
| `ATLAS_CLAUDE_HOME` | Claude Code settings folder, for custom subagents (default `~/.claude`) |
| `ATLAS_CCTOP_DIR` | cctop data folder for live status (default `~/.cctop`) |
| `ATLAS_NO_CACHE=1` | Turn off the summary cache |
| `ATLAS_CACHE_DIR` | Move the cache (default `~/.cache/all-sessions-atlas`) |
| `ALL_SESSIONS_COMPACT=1` / `0` | Force the compact or full layout |
| `NO_COLOR=1` | Plain output |

<h2>How It Works</h2>

Each agent has an adapter that turns its storage into the same session record: id, folder, last activity, name, first prompt, message count and context usage. Claude Code and Codex keep one JSONL file per session. OpenCode keeps a SQLite database, which is opened read-only. Actions run the agent's own CLI from the session's folder:

| Agent | Open | Rename | Delete |
|---|---|---|---|
| Claude Code | `claude --resume <id>` | adds the name records `/rename` writes to its transcript, without opening it | removes the transcript file |
| Codex | `codex resume <id>` | Atlas keeps the name; `/rename` inside the session also works | `codex delete <id>` |
| OpenCode | `opencode --session <id>` | Atlas keeps the name; `/rename` or Ctrl+R inside the session also works | `opencode session delete <id>` |

<h2>Known Limitations</h2>

- **OpenCode** support is checked against one real session from OpenCode 2.5.1. Older releases that stored sessions as JSON files are not read. The desktop app and the CLI share one database, so both are covered.
- **Every new session must be named.** Start New Session and Continue in… ask for a name before the agent starts; Enter with no name asks again, Esc cancels. Claude Code gets it with `claude --name`. Codex and OpenCode can rename a session from inside it (`/rename`) but take no name when one starts, so Atlas keeps the name (in `~/.local/state/all-sessions-atlas/names.json`, or `ATLAS_STATE_DIR`) and gives it to the session that agent creates in that folder next.
- **Rename** works for every agent from the list, without opening the session. Names Atlas keeps for Codex and OpenCode show in Atlas only, not in those agents' own pickers. If you later rename the session inside Codex or OpenCode with `/rename`, that newer name wins in Atlas too (their automatic first name doesn't count as a rename).
- Archived Codex sessions and OpenCode child sessions are left out, as the agents' own pickers do.
- Claude Code's context figure assumes the 200K standard window; extended-context sessions can hold more.
- Cloud Sessions and the Homebrew formula from Claude Code Sessions Viewer are not carried over yet. Running sessions come from cctop instead of `claude agents`.

<h2>License</h2>

MIT. See [LICENSE](LICENSE), including third-party acknowledgments.

<h2>Contributing</h2>

See [CONTRIBUTING.md](CONTRIBUTING.md). New agents are welcome.

<h2>Related Projects</h2>

- [Claude Code Sessions Viewer](https://github.com/maxhayim/claude-code-sessions-viewer): the Claude Code-only predecessor, with Live and Cloud sessions

<h2>Acknowledgments</h2>

- [fzf](https://github.com/junegunn/fzf) by Junegunn Choi
- [cctop](https://github.com/st0012/cctop) by st0012, for live session status
- Claude Code (Anthropic), Codex CLI (OpenAI) and OpenCode, whose local session files this reads
