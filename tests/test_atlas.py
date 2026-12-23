"""Run with: python3 -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixtures  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "plugins" / "all-sessions-atlas" / "scripts" / "all_sessions.py"
BROWSER = REPO / "bin" / "all-sessions"


class AtlasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.env = dict(os.environ, **fixtures.build(cls.tmp))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_cli(self, *args, env=None):
        result = subprocess.run(
            [sys.executable, str(CLI), *args], capture_output=True, text=True, env=env or self.env
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def sessions(self, *args):
        return {s["session_id"]: s for s in json.loads(self.run_cli("--json", *args))}

    # --- adapters ---------------------------------------------------------

    def test_lists_every_agent(self):
        found = self.sessions()
        self.assertEqual(
            sorted(found),
            sorted([
                "11111111-aaaa-4aaa-8aaa-111111111111",
                "22222222-bbbb-4bbb-8bbb-222222222222",
                "019a0000-1111-7222-8333-444444444444",
                "ses_top",
            ]),
        )

    def test_claude_session(self):
        s = self.sessions()["11111111-aaaa-4aaa-8aaa-111111111111"]
        self.assertEqual(s["agent"], "claude")
        self.assertEqual(s["name"], "login fix")
        self.assertEqual(s["preview"], "Fix the login bug")  # slash-command noise skipped
        self.assertEqual(s["cwd"], "/tmp/alpha")
        self.assertEqual(s["messages"], 4)
        self.assertEqual(s["tokens_used"], 72000)  # newest non-zero usage
        self.assertEqual(s["context_window"], 200000)
        self.assertTrue(s["window_estimated"])

    def test_claude_extended_context(self):
        root = self.tmp / "extended-case"
        fixtures._jsonl(root / "-tmp-x" / "44444444-dddd-4ddd-8ddd-444444444444.jsonl", [
            {"type": "user", "cwd": "/tmp/x", "message": {"role": "user", "content": "big job"}},
            {"type": "assistant", "message": {"role": "assistant", "content": "ok",
                                               "usage": {"input_tokens": 5, "cache_read_input_tokens": 211000}}},
        ])
        env = dict(self.env, ATLAS_CLAUDE_DIR=str(root), ATLAS_CACHE_DIR=str(root / "cache"))
        s = json.loads(self.run_cli("--agent=claude", "--json", env=env))[0]
        self.assertEqual((s["tokens_used"], s["context_window"]), (211005, 1_000_000))
        info = self.run_cli("--info", "claude", s["session_id"], s["path"], env=env)
        self.assertIn("211,005 used / 788,995 left of 1,000,000 (extended context)", info)

    def test_rename_claude_from_outside_the_session(self):
        root = self.tmp / "rename-case"
        sid = "55555555-eeee-4eee-8eee-555555555555"
        path = root / "-tmp-y" / f"{sid}.jsonl"
        fixtures._jsonl(path, [
            {"type": "user", "cwd": "/tmp/y", "message": {"role": "user", "content": "first prompt"}},
            {"type": "assistant", "message": {"role": "assistant", "content": "ok"}},
        ])
        path.write_text(path.read_text().rstrip("\n"))   # no final newline: must not glue lines
        env = dict(self.env, ATLAS_CLAUDE_DIR=str(root), ATLAS_CACHE_DIR=str(root / "cache"))
        self.assertEqual(json.loads(self.run_cli("--agent=claude", "--json", env=env))[0]["name"], None)
        self.run_cli("--rename", "claude", sid, "Payments rework", str(path), env=env)
        s = json.loads(self.run_cli("--agent=claude", "--json", env=env))[0]
        self.assertEqual(s["name"], "Payments rework")
        lines = path.read_text().splitlines()
        self.assertEqual([json.loads(l)["type"] for l in lines[-2:]], ["custom-title", "agent-name"])
        self.assertEqual(len(lines), 4)   # every original line intact, two added
        self.assertEqual(s["messages"], 2)

    def test_claude_preview_flattens_lines(self):
        s = self.sessions()["22222222-bbbb-4bbb-8bbb-222222222222"]
        self.assertEqual(s["preview"], "Write the docs")
        self.assertIsNone(s["name"])
        self.assertIsNone(s["tokens_used"])

    def test_codex_session(self):
        s = self.sessions()["019a0000-1111-7222-8333-444444444444"]
        self.assertEqual(s["agent"], "codex")
        self.assertEqual(s["name"], "Dark mode")  # newest thread name wins
        self.assertEqual(s["preview"], "Add a dark mode")  # injected context skipped
        self.assertEqual(s["cwd"], "/tmp/beta")
        self.assertEqual(s["messages"], 2)
        self.assertEqual(s["tokens_used"], 17123)
        self.assertEqual(s["context_window"], 258400)
        self.assertFalse(s["window_estimated"])

    def test_opencode_session(self):
        s = self.sessions()["ses_top"]
        self.assertEqual(s["agent"], "opencode")
        self.assertEqual(s["name"], "Refactor parser")
        self.assertEqual(s["preview"], "Split the parser module")
        self.assertEqual(s["cwd"], "/tmp/gamma")
        self.assertEqual(s["messages"], 2)
        self.assertEqual(int(s["mtime"]), 1_700_000_300)  # milliseconds converted

    def test_missing_stores_are_fine(self):
        env = dict(self.env, ATLAS_CLAUDE_DIR="/nonexistent", ATLAS_CODEX_DIR="/nonexistent",
                   ATLAS_OPENCODE_DB="/nonexistent/db")
        self.assertIn("No sessions found", self.run_cli(env=env))

    # --- output -----------------------------------------------------------

    def test_human_list_is_alphabetical_and_grouped(self):
        out = self.run_cli()
        self.assertIn("4 session(s) (Claude 2, Codex 1, OpenCode 1, 1 running now)", out)
        order = [out.index(t) for t in ("Dark mode", "login fix", "Refactor parser", "Write the docs")]
        self.assertEqual(order, sorted(order))
        for letter in ("§ D", "§ L", "§ R", "§ W"):
            self.assertIn(letter, out)
        self.assertNotIn("[Codex]", out)  # the old tag is gone
        self.assertIn("Dark mode | Current Agent: Codex", out)
        self.assertIn("Refactor parser | Current Agent: OpenCode", out)

    def test_sort_by_date(self):
        out = self.run_cli("--sort-by=date")
        self.assertLess(out.index("Refactor parser"), out.index("login fix"))

    def test_agent_filter(self):
        self.assertEqual(list(self.sessions("--agent=codex")), ["019a0000-1111-7222-8333-444444444444"])
        self.assertEqual(len(self.sessions("--agent=claude,opencode")), 3)

    def test_unknown_agent(self):
        result = subprocess.run([sys.executable, str(CLI), "--agent=nope"], capture_output=True,
                                text=True, env=self.env)
        self.assertEqual(result.returncode, 2)

    def test_agents_counts(self):
        rows = [line.split("\t") for line in self.run_cli("--agents").splitlines()]
        self.assertEqual(rows, [["claude", "Claude", "2"], ["codex", "Codex", "1"], ["opencode", "OpenCode", "1"]])

    def test_tsv_columns(self):
        lines = self.run_cli("--tsv", "--grouped").splitlines()
        for line in lines:
            self.assertEqual(len(line.split("\t")), 9, line)
        rows = [line.split("\t") for line in lines if line.split("\t")[3]]
        self.assertEqual(len(rows), 4)
        codex_row = next(r for r in rows if r[4] == "codex")
        self.assertEqual(codex_row[2], "/tmp/beta")
        self.assertEqual(codex_row[6], "Dark mode | Current Agent: Codex")
        self.assertEqual(sum(1 for line in lines if "§" in line), 4)

    def test_info_and_conversation(self):
        claude_path = self.sessions()["11111111-aaaa-4aaa-8aaa-111111111111"]["path"]
        info = self.run_cli("--info", "claude", "11111111-aaaa-4aaa-8aaa-111111111111", claude_path, "when", "/tmp/alpha")
        self.assertIn("Agent: Claude", info)
        self.assertIn("Context: 72,000 used / 128,000 left of 200,000", info)
        conv = self.run_cli("--conversation", "claude", "x", claude_path)
        self.assertIn("[You] Fix the login bug", conv)
        self.assertIn("[Claude] Looking now. [used tool: Read]", conv)
        self.assertNotIn("/clear", conv)

        s = self.sessions()["019a0000-1111-7222-8333-444444444444"]
        conv = self.run_cli("--conversation", "codex", s["session_id"], s["path"])
        self.assertEqual(conv.count("[You]"), 1)
        self.assertIn("[Codex] Done, dark mode added.", conv)
        info = self.run_cli("--info", "codex", s["session_id"], s["path"])
        self.assertIn("17,123 used", info)

        s = self.sessions()["ses_top"]
        conv = self.run_cli("--conversation", "opencode", "ses_top", s["path"])
        self.assertIn("[You] Split the parser module", conv)
        self.assertIn("[OpenCode] Split into three files.", conv)
        info = self.run_cli("--info", "opencode", "ses_top", s["path"])
        self.assertIn("Ran with: agent build, model ollama/qwen3", info)

    def test_cache_gives_same_result_and_notices_changes(self):
        root = self.tmp / "cache-case"
        env = dict(os.environ, **fixtures.build(root))
        first = self.run_cli("--json", env=env)
        self.assertTrue((root / "cache" / "index-v3.json").is_file())
        self.assertEqual(first, self.run_cli("--json", env=env))
        path = next(Path(s["path"]) for s in json.loads(first) if s["name"] == "login fix")
        with path.open("a") as f:
            f.write(json.dumps({"type": "agent-name", "agentName": "Renamed"}, separators=(",", ":")) + "\n")
        self.assertIn("Renamed", self.run_cli(env=env))
        self.assertIn("Renamed", self.run_cli(env=dict(env, ATLAS_NO_CACHE="1")))

    # --- cctop live status ------------------------------------------------

    def test_live_status_from_cctop(self):
        found = self.sessions()
        live = {sid: s["live"] for sid, s in found.items() if s["live"]}
        self.assertEqual(list(live), ["11111111-aaaa-4aaa-8aaa-111111111111"])  # ended, hidden, dead skipped
        self.assertEqual(live["11111111-aaaa-4aaa-8aaa-111111111111"]["marker"], "● working")
        self.assertEqual(list(self.sessions("--live")), ["11111111-aaaa-4aaa-8aaa-111111111111"])
        out = self.run_cli()
        self.assertIn("1 running now", out)
        self.assertIn("login fix | ● working | Current Agent: Claude", out)
        row = next(r.split("\t") for r in self.run_cli("--tsv").splitlines() if r.split("\t")[3].startswith("1111"))
        self.assertEqual(row[7:], ["working", "org.tabby"])
        info = self.run_cli("--info", "claude", "11111111-aaaa-4aaa-8aaa-111111111111", row[5])
        self.assertIn("Running now: ● working in Tabby", info)
        self.assertIn("branch main", info)

    def test_without_cctop_nothing_is_live(self):
        env = dict(self.env, ATLAS_CCTOP_DIR=str(self.tmp / "no-cctop"))
        self.assertFalse(any(s["live"] for s in json.loads(self.run_cli("--json", env=env))))
        self.assertNotIn("running now", self.run_cli(env=env))

    def test_browser_accepts_live_filter(self):
        out = self.run_browser("--agent=live", ALL_SESSIONS_DIAGNOSTIC="1", COLUMNS="200", LINES="50").stdout
        self.assertIn("FILTER=live", out)

    # --- hand-off ---------------------------------------------------------

    def test_handoff_prompt(self):
        s = self.sessions()["11111111-aaaa-4aaa-8aaa-111111111111"]
        out = self.run_cli("--handoff", "claude", s["session_id"], s["path"], "/tmp/alpha", "codex")
        self.assertIn('started in a Claude session named "login fix" in /tmp/alpha', out)
        self.assertIn("<previous-conversation>\n[You] Fix the login bug", out)
        self.assertIn("[Claude] Looking now. [used tool: Read]", out)
        self.assertIn("Here is all of it", out)
        self.assertIn(s["path"], out)
        oc = self.sessions()["ses_top"]
        out = self.run_cli("--handoff", "opencode", "ses_top", oc["path"], "/tmp/gamma", "claude")
        self.assertIn("[OpenCode] Split into three files.", out)
        self.assertIn("OpenCode session ses_top", out)

    def test_handoff_keeps_the_newest_messages_within_budget(self):
        root = self.tmp / "long-case"
        proj = root / "-tmp-long"
        rows = [{"type": "user", "cwd": "/tmp/long", "message": {"role": "user", "content": f"message {i} " + "x" * 3000}}
                for i in range(20)]
        fixtures._jsonl(proj / "33333333-cccc-4ccc-8ccc-333333333333.jsonl", rows)
        env = dict(self.env, ATLAS_CLAUDE_DIR=str(root), ATLAS_CACHE_DIR=str(root / "cache"))
        out = self.run_cli("--handoff", "claude", "33333333-cccc-4ccc-8ccc-333333333333",
                           str(proj / "33333333-cccc-4ccc-8ccc-333333333333.jsonl"), "/tmp/long", "codex", env=env)
        self.assertIn("message 19 ", out)       # newest kept
        carried = out.split("<previous-conversation>")[1]
        self.assertNotIn("message 0 ", carried)  # oldest dropped (it still names the session)
        self.assertIn("the last 5 of 20 messages", out)
        self.assertIn(" […]", out)              # long messages shortened

    # --- launcher ---------------------------------------------------------

    def fake_agents(self):
        """claude/codex/opencode stand-ins that log their folder and arguments."""
        fake = self.tmp / "fakebin"
        if not fake.is_dir():
            fake.mkdir()
            for name in ("claude", "codex", "opencode"):
                path = fake / name
                path.write_text('#!/bin/bash\n{ printf "%s|%s|" "$(basename "$0")" "$PWD"; printf "[%s]" "$@"; echo; }'
                                f' >> "{self.tmp}/fake.log"\n')
                path.chmod(0o755)
        log = self.tmp / "fake.log"
        if log.exists():
            log.unlink()
        return fake, log

    def test_launcher_runs_each_agent_the_right_way(self):
        fake, log = self.fake_agents()
        state = self.tmp / "launcher-state"
        env = {"PATH": f"{fake}:/usr/bin:/bin", "ATLAS_STATE_DIR": str(state)}
        prompt = self.tmp / "prompt.txt"
        cases = [
            (["claude", str(self.tmp), "sid1", "", ""], "claude|{}|[--resume][sid1]"),
            (["codex", str(self.tmp), "sid2", "", ""], "codex|{}|[resume][sid2]"),
            (["opencode", str(self.tmp), "sid3", "", ""], "opencode|{}|[--session][sid3]"),
            (["claude", "", "", "", "my name"], "claude|{}|[--name][my name]"),
            (["codex", str(self.tmp), "", "PROMPT", ""], "codex|{}|[carry this over]"),
            (["opencode", str(self.tmp), "", "PROMPT", ""], "opencode|{}|[--prompt][carry this over]"),
            (["claude", str(self.tmp), "", "PROMPT", ""], "claude|{}|[carry this over]"),
            (["claude", str(self.tmp), "", "PROMPT", "handed over"], "claude|{}|[--name][handed over][carry this over]"),
            (["codex", str(self.tmp), "", "", "codex name"], "codex|{}|[]"),
        ]
        for args, expected in cases:
            if "PROMPT" in args:
                prompt.write_text("carry this over")
                args = [str(prompt) if a == "PROMPT" else a for a in args]
            result = subprocess.run(["bash", str(BROWSER), "--run", *args], capture_output=True, text=True,
                                    env=env, cwd=str(self.tmp))
            self.assertEqual(result.returncode, 0, result.stderr)
            # macOS shows the temp folder as /var/… or /private/var/…; compare one form.
            def norm(text):
                return text.replace("/private/var/", "/var/")
            self.assertEqual(norm(log.read_text().splitlines()[-1]), norm(expected.format(self.tmp)))
            self.assertFalse(prompt.exists(), "prompt file must be deleted after use")
        # Codex can't take a name itself: Atlas noted it for the session it starts.
        pending = json.loads((state / "names.json").read_text())["pending"]
        self.assertEqual([(p["agent"], p["name"]) for p in pending], [("codex", "codex name")])

    def test_launcher_rejects_bad_calls(self):
        self.assertEqual(self.run_browser("--run", "claude").returncode, 2)
        self.assertEqual(self.run_browser("--run", "nope", "", "", "", "").returncode, 2)

    # --- names given in Atlas ---------------------------------------------

    def test_new_session_gets_the_name_given_before_it_started(self):
        import time
        root = self.tmp / "naming"
        codex_home = root / "codex"
        day = codex_home / "sessions" / "2026" / "12" / "23"
        day.mkdir(parents=True, exist_ok=True)
        work, other = root / "work", root / "other"
        work.mkdir(exist_ok=True)
        other.mkdir(exist_ok=True)
        env = dict(self.env, ATLAS_CODEX_DIR=str(codex_home), ATLAS_STATE_DIR=str(root / "state"),
                   ATLAS_CACHE_DIR=str(root / "cache"))

        def rollout(sid, cwd):
            stamp = time.strftime("%Y-%m-%dT%H-%M-%S")
            (day / f"rollout-{stamp}-{sid}.jsonl").write_text("\n".join(json.dumps(r) for r in [
                {"type": "session_meta", "payload": {"id": sid, "cwd": str(cwd)}},
                {"type": "response_item", "payload": {"type": "message", "role": "user",
                                                      "content": [{"type": "input_text", "text": "hi"}]}},
            ]) + "\n")

        old = "019b0000-0000-7000-8000-000000000001"
        rollout(old, work)                       # began before the name was given
        time.sleep(6)
        self.run_cli("--name-new", "codex", str(work), "Billing fix", env=env)
        new = "019b0000-0000-7000-8000-000000000002"
        elsewhere = "019b0000-0000-7000-8000-000000000003"
        rollout(elsewhere, other)                # another folder: not this one
        rollout(new, work)

        got = {s["session_id"]: s for s in json.loads(self.run_cli("--json", "--agent=codex", env=env))}
        self.assertEqual(got[new]["name"], "Billing fix")
        self.assertNotEqual(got[old].get("name"), "Billing fix")
        self.assertNotEqual(got[elsewhere].get("name"), "Billing fix")
        state = json.loads((root / "state" / "names.json").read_text())
        self.assertEqual(state["pending"], [])  # claimed, so no longer pending

        self.run_cli("--rename", "codex", old, "Earlier try", env=env)
        got = {s["session_id"]: s for s in json.loads(self.run_cli("--json", "--agent=codex", env=env))}
        self.assertEqual(got[old]["name"], "Earlier try")
        self.assertEqual(got[new]["name"], "Billing fix")

        def codex_names(**names):
            # Codex's own thread names, as its session_index.jsonl keeps them.
            with open(codex_home / "session_index.jsonl", "a") as f:
                for sid, name in names.items():
                    f.write(json.dumps({"id": sid, "thread_name": name,
                                        "updated_at": "2026-12-23T12:00:00Z"}) + "\n")

        def listed():
            return {s["session_id"]: s["name"]
                    for s in json.loads(self.run_cli("--json", "--agent=codex", env=env))}

        # Codex names the new thread after its first message: not a rename.
        codex_names(**{new: "hi"})
        self.assertEqual(listed()[new], "Billing fix")
        # /rename inside Codex later: Codex's newer name wins.
        codex_names(**{new: "Renamed in Codex"})
        self.assertEqual(listed()[new], "Renamed in Codex")
        # The same for a session renamed in Atlas after Codex had named it.
        codex_names(**{old: "hi"})
        self.run_cli("--rename", "codex", old, "Atlas name", env=env)
        self.assertEqual(listed()[old], "Atlas name")
        self.assertEqual(listed()[old], "Atlas name")
        codex_names(**{old: "Codex rename"})
        self.assertEqual(listed()[old], "Codex rename")

    # --- project grouping --------------------------------------------------

    def test_project_from_any_remote_or_repo_folder(self):
        sys.path.insert(0, str(CLI.parent))
        from atlas import core
        fork = self.tmp / "Shop App" / "Repo"
        (fork / "sub").mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(fork)], check=True)
        subprocess.run(["git", "-C", str(fork), "remote", "add", "fork",
                        "https://github.com/someone/shop-app.git"], check=True)
        local = self.tmp / "Notes Project" / "Repo"
        local.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(local)], check=True)
        plain = self.tmp / "loose-folder"
        plain.mkdir(exist_ok=True)
        core._repo_cache.clear()
        self.assertEqual(core.repo_name(str(fork)), ("shop-app", True))
        self.assertEqual(core.repo_name(str(fork / "sub")), ("shop-app", True))
        self.assertEqual(core.repo_name(str(local)), ("Notes Project", True))
        self.assertEqual(core.repo_name(str(plain)), ("loose-folder", False))

    # --- installed agents -------------------------------------------------

    def test_installed_agents(self):
        bin_dir = self.tmp / "agentbin"
        bin_dir.mkdir(exist_ok=True)
        scripts = {
            "claude": 'echo "2.1.0 (Claude Code)"',
            "codex": 'echo "codex-cli 0.9.1"',
            "gemini": 'echo "0.3.0"',
            "opencode": 'if [ "$1" = debug ]; then echo \'[{"id":"build","name":"Build","mode":"primary"},'
                        '{"id":"title","name":"Title","hidden":true},{"id":"review","name":"Reviewer","mode":"subagent"}]\'; '
                        'else echo "opencode v2.5.1"; fi',
        }
        for name, body in scripts.items():
            (bin_dir / name).write_text(f"#!/bin/sh\n{body}\n")
            (bin_dir / name).chmod(0o755)
        home = self.tmp / "claude-home"
        (home / "agents").mkdir(parents=True, exist_ok=True)
        (home / "agents" / "reviewer.md").write_text("---\nname: code-reviewer\ndescription: x\n---\nbody\n")
        plugin = self.tmp / "plugin-install"
        (plugin / "agents").mkdir(parents=True, exist_ok=True)
        (plugin / "agents" / "helper.md").write_text("no frontmatter\n")
        (home / "plugins").mkdir(exist_ok=True)
        (home / "plugins" / "installed_plugins.json").write_text(json.dumps(
            {"version": 2, "plugins": {"tools@market": [{"installPath": str(plugin)}]}}))
        env = dict(self.env, PATH=f"{bin_dir}:/usr/bin:/bin", ATLAS_CLAUDE_HOME=str(home))

        line = self.run_cli("--installed-line", env=env).strip()
        self.assertEqual(line, "Agents installed: Claude Code · Codex · OpenCode · Gemini CLI")

        out = self.run_cli("--installed", env=env)
        self.assertIn("4 agent program(s) installed", out)
        self.assertIn("Claude Code 2.1.0", out)
        self.assertIn("Agents: code-reviewer, helper (plugin tools)", out)
        self.assertIn("Codex 0.9.1", out)
        self.assertIn("No custom agents in this program.", out)
        self.assertIn("OpenCode 2.5.1", out)
        self.assertIn("Agents: Build, Reviewer (subagent)", out)   # hidden helper left out
        self.assertIn("Gemini CLI 0.3.0", out)
        self.assertIn("Sessions not listed yet", out)

    def test_no_agents_installed(self):
        env = dict(self.env, PATH="/usr/bin:/bin")
        self.assertIn("No coding-agent programs", self.run_cli("--installed", env=env))

    # --- browser (non-interactive paths) ----------------------------------

    def run_browser(self, *args, **extra):
        env = dict(self.env, **extra)
        return subprocess.run(["bash", str(BROWSER), *args], capture_output=True, text=True, env=env)

    def test_browser_help_and_version(self):
        self.assertIn("Usage: all-sessions", self.run_browser("--help").stdout)
        self.assertIn("All Sessions Atlas", self.run_browser("--version").stdout)

    def test_browser_rejects_bad_input(self):
        self.assertEqual(self.run_browser("--agent=nope").returncode, 2)
        self.assertEqual(self.run_browser("--bogus").returncode, 2)

    def test_browser_layout_detection(self):
        out = self.run_browser(ALL_SESSIONS_DIAGNOSTIC="1", COLUMNS="60", LINES="20").stdout
        self.assertIn("COMPACT=1", out)
        out = self.run_browser("--agent=codex", ALL_SESSIONS_DIAGNOSTIC="1", COLUMNS="200", LINES="50").stdout
        self.assertIn("COMPACT=0", out)
        self.assertIn("FILTER=codex", out)
        out = self.run_browser("--compact", ALL_SESSIONS_DIAGNOSTIC="1", COLUMNS="200", LINES="50").stdout
        self.assertIn("COMPACT=1", out)
        out = self.run_browser("--no-workspace", ALL_SESSIONS_DIAGNOSTIC="1", COLUMNS="200", LINES="50").stdout
        self.assertIn("WORKSPACE=0", out)

    def test_tabs_are_the_default_when_tmux_exists(self):
        fake = self.tmp / "tmuxbin"
        fake.mkdir(exist_ok=True)
        (fake / "tmux").write_text("#!/bin/sh\nexit 0\n")
        (fake / "tmux").chmod(0o755)
        diag = dict(ALL_SESSIONS_DIAGNOSTIC="1", COLUMNS="200", LINES="50")
        out = self.run_browser(PATH=f"{fake}:/usr/bin:/bin", **diag).stdout
        self.assertIn("WORKSPACE=1 IN_WORKSPACE=0", out)
        out = self.run_browser(PATH="/usr/bin:/bin", **diag).stdout  # no tmux here
        self.assertIn("WORKSPACE=0", out)


if __name__ == "__main__":
    unittest.main()
