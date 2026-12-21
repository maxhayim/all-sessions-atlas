---
description: List every Claude Code, Codex and OpenCode session on this machine, alphabetically
argument-hint: "[claude|codex|opencode] [--sort-by=date]"
---

Run this command and show me the full output exactly as printed. If I gave an agent name ($ARGUMENTS), add `--agent=<name>`; pass any `--sort-by=` flag through unchanged:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/all_sessions.py"
```

After the output, say which session was most recently active and which agent it belongs to. Offer the command that resumes a session I pick: `claude --resume <id>`, `codex resume <id>` or `opencode --session <id>`, run from that session's folder.
