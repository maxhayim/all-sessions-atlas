# Contributing

Thanks for helping. All Sessions Atlas has no build step: it is Python
(standard library only, 3.9+) plus one Bash script that drives fzf.

```bash
git clone https://github.com/maxhayim/all-sessions-atlas.git
cd all-sessions-atlas

# Plain-text list:
python3 plugins/all-sessions-atlas/scripts/all_sessions.py

# Visual browser (requires fzf):
./bin/all-sessions
```

## Adding an agent

Each agent is one module in `plugins/all-sessions-atlas/scripts/atlas/adapters/`
with `KEY`, `LABEL`, `CLI`, `sessions()` and `conversation(path, session_id)`.
Register it in `adapters/__init__.py`, add its open/delete commands to
`bin/all-sessions`, and add synthetic data for it to `tests/fixtures.py`.
Please check field names against real session files, and say in the pull
request which agent version you checked.

## Testing

- `python3 -m unittest discover -s tests` runs everything against synthetic
  fixtures. Never commit real session data.
- `ALL_SESSIONS_DIAGNOSTIC=1 ./bin/all-sessions` prints the detected layout
  and installed agents, then exits before fzf starts.
- `shellcheck -x bin/all-sessions` must pass.
- Validate manifest changes with `python3 -m json.tool <file>`, and keep the
  version in `atlas/__init__.py`, `plugin.json` and `marketplace.json` in step.

## Reporting issues

Use the issue templates. Include your OS, the agents involved and their
versions, and `fzf --version` if the browser is affected.
