"""One module per agent. Each exposes KEY, LABEL, CLI, sessions() and
conversation(path, session_id). To add an agent, write a module with the
same shape and list it here."""
from . import claude, codex, opencode

ADAPTERS = {m.KEY: m for m in (claude, codex, opencode)}
