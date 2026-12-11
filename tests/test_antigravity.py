"""Tests for the kit's Antigravity side: agents rendered from one source per role, the two hooks'
`--format antigravity`, and the kit's group in .agents/hooks.json
(docs/plans/2026-12-10-agent-workflow.md, T8 and T9).

    python3 -m unittest tests.test_antigravity

The payloads follow Antigravity's hooks documentation. Nothing here runs Antigravity itself; the
owner checks the same behaviour in real sessions (T11).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_kit import PLUGIN, Repo, run  # noqa: E402

GUARD = ".agent-workflow/hooks/guard-default-branch.py"
STOP = ".agent-workflow/hooks/stop-checks.py"
# Every tool name the kit writes for Antigravity must be one its hooks documentation names.
DOCUMENTED_TOOLS = {"read_file", "write_file", "edit_file", "run_command", "manage_task", "search_web"}
# The agent files as pull request 3 shipped them; the Claude Code renderer must reproduce them.
PR3_AGENT_SHA256 = {
    "architect": "e8ed5404252d53101a668691c2f2c7ec0bd335c265c150861229887002c614cd",
    "executor": "ef1ebb56fd8302c4741ca4ef61eb42566298c7d8d4b86de3c8beb140d90d8c8b",
    "explore": "3afae9856a116d7ec4074cbe093f082bb98877fee97cad04751104454cee18c7",
    "planner": "e3ee894156ee5dfde9c1fd297b8ecc4fdf388ed0d8f725403939bd805acfe935",
    "reviewer": "3f7c1e7031c6ef0ba40f6a7b208d1bcc588ec44468e67cf4969c8bb861d0185a",
}


def header(text: str) -> dict:
    """The flat frontmatter of an Antigravity agent, with JSON values decoded."""
    head = text.split("\n---\n", 1)[0].removeprefix("---\n")
    fields = {}
    for line in head.split("\n"):
        key, _, value = line.partition(": ")
        fields[key] = json.loads(value) if value[:1] in '"[' or value in ("true", "false") else value
    return fields


class AgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path
        self.repo.kit("init", "--level", "full", "--tools", "claude,antigravity")

    def tearDown(self) -> None:
        self.repo.close()

    def test_claude_codes_agents_are_byte_identical_to_pull_request_3(self) -> None:
        for role, digest in PR3_AGENT_SHA256.items():
            data = (self.p / f".claude/agents/{role}.md").read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, role)

    def test_antigravity_agents_are_subagents_with_documented_tools_only(self) -> None:
        models = {"architect": "pro", "planner": "pro", "reviewer": "pro", "executor": "pro",
                  "explore": "flash"}
        for role, model in models.items():
            text = (self.p / f".agents/agents/{role}.md").read_text()
            fields = header(text)
            # Antigravity finds a subagent by its exact name, so it must be the name the shared
            # instructions use, the same as in Claude Code.
            claude_name = (self.p / f".claude/agents/{role}.md").read_text().split("\n")[1].removeprefix("name: ")
            self.assertEqual(fields["name"], claude_name)
            self.assertEqual(fields["name"], "Explore" if role == "explore" else role)
            self.assertEqual((fields["model"], fields["subagent"], fields["mainAgent"]), (model, True, False))
            self.assertLessEqual(set(fields["tools"]), DOCUMENTED_TOOLS, role)
            writes = {"write_file", "edit_file"} & set(fields["tools"])
            self.assertEqual(bool(writes), role == "executor", role)
            # The prompt is the same in both tools.
            claude = (self.p / f".claude/agents/{role}.md").read_text()
            self.assertEqual(text.split("\n---\n", 1)[1], claude.split("\n---\n", 1)[1])

    def test_a_description_with_a_colon_stays_one_string(self) -> None:
        fields = header((self.p / ".agents/agents/reviewer.md").read_text())
        self.assertIn(": those are read as diffs only", fields["description"])

    def test_every_rendered_entry_records_the_hash_of_its_output(self) -> None:
        # Readers that can't run the kit, such as the owner's baseline report, compare against it.
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("wk", str(PLUGIN / "bin/workflow-kit"))
        spec = importlib.util.spec_from_loader("wk", loader)
        wk = importlib.util.module_from_spec(spec)
        loader.exec_module(wk)
        entries = [e for e in json.loads((PLUGIN / "kit/manifest.json").read_text())["files"] if "render" in e]
        self.assertGreaterEqual(len(entries), 11)
        for e in entries:
            for tools in (("claude",), ("antigravity",), ("claude", "antigravity")):
                self.assertEqual(wk.sha(wk.entry_bytes(e, tools)), e.get("sha256"),
                                 f"{e['target']}: update its sha256 in the manifest with the renderer")

    def test_a_claude_only_repository_gets_no_antigravity_agents(self) -> None:
        other = Repo()
        try:
            other.kit("init", "--level", "full")
            self.assertFalse((other.path / ".agents").exists())
        finally:
            other.close()


class HooksJsonTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path

    def tearDown(self) -> None:
        self.repo.close()

    def hooks(self) -> dict:
        return json.loads((self.p / ".agents/hooks.json").read_text())

    def test_init_wires_both_hooks_with_their_timeouts(self) -> None:
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        group = self.hooks()["agent-workflow"]
        pre = group["PreToolUse"]
        self.assertIn("run_command", pre[0]["matcher"].split("|"))
        self.assertIn("read_file", pre[0]["matcher"].split("|"))
        self.assertIn(GUARD, pre[0]["hooks"][0]["command"])
        self.assertIn(STOP, pre[1]["hooks"][0]["command"])
        self.assertIn('"$f" baseline --format antigravity', pre[1]["hooks"][0]["command"])
        self.assertEqual(pre[1]["hooks"][0]["timeout"], 180)
        # Stop takes a flat list of handlers, not matcher groups.
        self.assertEqual(group["Stop"][0]["timeout"], 180)
        self.assertNotIn("matcher", group["Stop"][0])
        self.assertFalse((self.p / ".claude").exists())

    def test_a_second_sync_changes_nothing_and_other_groups_are_kept(self) -> None:
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        hooks = self.hooks()
        hooks["mine"] = {"PostToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "true"}]}]}
        (self.p / ".agents/hooks.json").write_text(json.dumps(hooks, indent=2) + "\n")
        before = (self.p / ".agents/hooks.json").read_bytes()
        out = self.repo.kit("sync", "--apply")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual((self.p / ".agents/hooks.json").read_bytes(), before)
        self.assertIn("mine", self.hooks())

    def test_add_tool_wires_hooks_json_and_keeps_claude_settings(self) -> None:
        self.repo.kit("init", "--level", "light")
        settings = (self.p / ".claude/settings.json").read_bytes()
        self.repo.kit("sync", "--apply", "--add-tool", "antigravity")
        self.assertIn("agent-workflow", self.hooks())
        self.assertEqual((self.p / ".claude/settings.json").read_bytes(), settings)

    def test_an_excluded_hook_is_unwired_and_the_enabled_flag_is_kept(self) -> None:
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        hooks = self.hooks()
        hooks["agent-workflow"]["enabled"] = False
        (self.p / ".agents/hooks.json").write_text(json.dumps(hooks))
        (self.p / STOP).unlink()
        self.repo.kit("exclude", STOP)
        self.repo.kit("sync", "--apply")
        group = self.hooks()["agent-workflow"]
        self.assertNotIn("Stop", group)
        self.assertEqual(len(group["PreToolUse"]), 1)
        self.assertIs(group["enabled"], False)

    def test_a_group_an_earlier_kit_wrote_is_brought_up_to_date(self) -> None:
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        hooks = self.hooks()
        group = hooks["agent-workflow"]
        # An earlier kit's shape: another matcher and timeout, the same kit commands.
        group["PreToolUse"][0]["matcher"] = "run_command|write_file"
        group["Stop"][0]["timeout"] = 60
        (self.p / ".agents/hooks.json").write_text(json.dumps(hooks))
        out = self.repo.kit("sync", "--apply")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn("merged   .agents/hooks.json", out.stdout)
        self.assertIn("edit_file", self.hooks()["agent-workflow"]["PreToolUse"][0]["matcher"])
        self.assertEqual(self.hooks()["agent-workflow"]["Stop"][0]["timeout"], 180)

    def test_a_hook_of_the_repos_own_inside_the_kits_group_is_reported(self) -> None:
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        hooks = self.hooks()
        hooks["agent-workflow"]["Stop"].append({"type": "command", "command": "./mine.sh"})
        (self.p / ".agents/hooks.json").write_text(json.dumps(hooks))
        out = self.repo.kit("sync", "--apply")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("REVIEW    .agents/hooks.json", out.stdout)
        self.assertEqual(self.hooks()["agent-workflow"]["Stop"][-1]["command"], "./mine.sh")

    def test_a_broken_hooks_file_is_reported_and_left_alone(self) -> None:
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        for text in ("{not json", "[1, 2]"):
            (self.p / ".agents/hooks.json").write_text(text)
            out = self.repo.kit("sync", "--apply")
            self.assertNotEqual(out.returncode, 0, text)
            self.assertIn("REVIEW    .agents/hooks.json", out.stdout)
            self.assertEqual((self.p / ".agents/hooks.json").read_text(), text)

    def test_the_matchers_name_exactly_the_tools_the_scripts_judge(self) -> None:
        import importlib.util
        def load(path: Path):
            spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        files = PLUGIN / "kit/files"
        guard, stop = load(files / GUARD), load(files / STOP)
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        pre = self.hooks()["agent-workflow"]["PreToolUse"]
        self.assertEqual(set(pre[0]["matcher"].split("|")),
                         guard.AG_SHELL_TOOLS | guard.AG_EDIT_TOOLS | guard.AG_READ_TOOLS)
        self.assertEqual(set(pre[1]["matcher"].split("|")), stop.AG_EDIT_TOOLS)
        self.assertEqual(guard.AG_EDIT_TOOLS, stop.AG_EDIT_TOOLS)

class GuardTests(unittest.TestCase):
    """The guard's `--format antigravity`, fed the payloads Antigravity's documentation shows."""

    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        run("git", "add", "-A", cwd=self.p)
        run("git", "commit", "-qm", "init", cwd=self.p)
        self.guard = self.p / GUARD

    def tearDown(self) -> None:
        self.repo.close()

    def call(self, name: str, args: dict, cwd: Path | None = None, guard: Path | None = None) -> dict:
        payload = {"conversationId": "c1", "hookEventName": "PreToolUse", "cwd": str(cwd or self.p),
                   "workspacePaths": [str(self.p)], "toolCall": {"id": "t1", "name": name, "args": args}}
        guard = guard or self.guard
        # Antigravity starts a workspace hook in the .agents/ folder that holds hooks.json.
        out = run(sys.executable, str(guard), "--format", "antigravity", stdin=json.dumps(payload),
                  cwd=guard.parents[2] / ".agents")
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = out.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1, f"stdout must hold the answer alone: {out.stdout!r}")
        answer = json.loads(lines[0])
        self.assertIn(answer["decision"], ("allow", "deny", "force_ask"))
        return answer

    def edit(self, relative: str, tool: str = "write_file") -> str:
        return self.call(tool, {"Path": str(self.p / relative), "Content": "x"})["decision"]

    def shell(self, command: str, cwd: Path | None = None) -> str:
        return self.call("run_command", {"CommandLine": command}, cwd=cwd)["decision"]

    def test_edits_on_main_are_denied_and_allowed_on_a_branch(self) -> None:
        for tool in ("write_file", "edit_file", "write_to_file", "replace_file_content"):
            self.assertEqual(self.edit("src/a.py", tool), "deny", tool)
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        self.assertEqual(self.edit("src/a.py"), "allow")

    def test_a_relative_path_is_read_from_the_commands_folder(self) -> None:
        (self.p / "sub").mkdir()
        answer = self.call("write_file", {"Path": "a.py", "Content": "x"}, cwd=self.p / "sub")
        self.assertEqual(answer["decision"], "deny")

    def test_commits_and_pushes_to_main_are_denied(self) -> None:
        self.assertEqual(self.shell('git commit -m "x"'), "deny")
        self.assertEqual(self.shell("git push origin main"), "deny")
        (self.p / "sub").mkdir()
        self.assertEqual(self.shell("git commit -m x", cwd=self.p / "sub"), "deny")
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        self.assertEqual(self.shell('git commit -m "x"'), "allow")
        self.assertEqual(self.shell("npm test"), "allow")

    def test_a_denial_carries_its_reason(self) -> None:
        answer = self.call("run_command", {"CommandLine": "git commit -m x"})
        self.assertIn("feature branch", answer["reason"])

    def test_the_deny_baseline_refuses_force_pushes_sudo_and_secret_files(self) -> None:
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        for command in ("git push --force", "git push -f origin feature", "sudo rm -rf /tmp/x",
                        "cd /tmp && sudo ls"):
            self.assertEqual(self.shell(command), "deny", command)
        for name in (".env", ".env.local", ".env.dev.local", ".env.production", "app/.env"):
            answer = self.call("read_file", {"Path": str(self.p / name)})
            self.assertEqual(answer["decision"], "deny", name)
        for name in (".env.example", "README.md"):
            self.assertEqual(self.call("view_file", {"Path": str(self.p / name)})["decision"], "allow", name)

    def test_the_opt_out_list_drops_a_rule_in_antigravity_too(self) -> None:
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        cfg = self.p / ".agent-workflow/config.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()),
                                   "permissions_deny_opt_out": ["Bash(sudo *)", "Read(**/.env)"]}))
        self.assertEqual(self.shell("sudo ls"), "allow")
        self.assertEqual(self.call("read_file", {"Path": str(self.p / ".env")})["decision"], "allow")
        self.assertEqual(self.shell("git push --force"), "deny")

    def test_edits_to_the_kits_folder_ask_first(self) -> None:
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        self.assertEqual(self.edit(".agent-workflow/config.json"), "force_ask")
        self.assertEqual(self.edit("docs/notes.md"), "allow")

    def test_a_worktree_is_judged_by_its_own_branch(self) -> None:
        wt = self.p / ".claude/worktrees/w"
        run("git", "worktree", "add", "-q", "-b", "w", str(wt), cwd=self.p)
        self.assertEqual(self.edit(".claude/worktrees/w/a.py"), "allow")
        # A session in the worktree runs the worktree's own copy of the guard.
        answer = self.call("write_file", {"Path": str(wt / "a.py")}, cwd=wt, guard=wt / GUARD)
        self.assertEqual(answer["decision"], "allow")
        self.assertEqual(self.edit("a.py"), "deny")  # the main checkout is still on main

    def test_a_subagent_worktree_outside_the_repository_is_not_blocked_by_either_copy(self) -> None:
        # Antigravity's subagents with workspace "branch" or "share" work in a worktree outside the
        # repository, on a branch of their own, and both copies of the guard run for each call:
        # the worktree's own and the parent repository's, which may sit on main.
        wt = self.repo.tmp / "agy-worktrees" / "conv-1"
        run("git", "worktree", "add", "-q", "-b", "subagent-Branch-Worker-self-1", str(wt), cwd=self.p)
        for guard in (wt / GUARD, self.guard):
            self.assertEqual(self.call("edit_file", {"Path": str(wt / "a.py")}, cwd=wt, guard=guard)["decision"],
                             "allow", guard)
            self.assertEqual(self.call("run_command", {"CommandLine": "git commit -m x"}, cwd=wt,
                                       guard=guard)["decision"], "allow", guard)
        # The parent checkout itself is still guarded.
        self.assertEqual(self.edit("a.py"), "deny")

    def test_garbage_input_is_allowed_with_a_decision(self) -> None:
        out = run(sys.executable, str(self.guard), "--format", "antigravity", stdin="not json")
        self.assertEqual((out.returncode, json.loads(out.stdout)), (0, {"decision": "allow"}))

    def test_an_older_cwd_argument_is_honoured(self) -> None:
        (self.p / "sub").mkdir()
        outside = self.repo.tmp / "outside"
        outside.mkdir()
        answer = self.call("run_command", {"CommandLine": "git commit -m x", "Cwd": str(self.p / "sub")},
                           cwd=outside)
        self.assertEqual(answer["decision"], "deny")

    def test_tools_the_guard_doesnt_judge_are_allowed(self) -> None:
        self.assertEqual(self.call("search_web", {"query": "x"})["decision"], "allow")


class WiredCommandTests(unittest.TestCase):
    """The command .agents/hooks.json runs, started from the folders a hook may start in."""

    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        run("git", "add", "-A", cwd=self.p)
        run("git", "commit", "-qm", "init", cwd=self.p)
        hooks = json.loads((self.p / ".agents/hooks.json").read_text())
        self.command = hooks["agent-workflow"]["PreToolUse"][0]["hooks"][0]["command"]
        self.payload = json.dumps({"cwd": str(self.p), "workspacePaths": [str(self.p)],
                                   "toolCall": {"name": "write_file", "args": {"Path": str(self.p / "a.py")}}})

    def tearDown(self) -> None:
        self.repo.close()

    def answer(self, folder: Path) -> dict:
        out = subprocess.run(["sh", "-c", self.command], cwd=folder, input=self.payload,
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_it_finds_the_guard_from_the_root_from_agents_and_from_a_subfolder(self) -> None:
        (self.p / "src/deep").mkdir(parents=True)
        for folder in (self.p, self.p / ".agents", self.p / "src/deep"):
            self.assertEqual(self.answer(folder)["decision"], "deny", folder)

    def test_outside_a_repository_or_without_the_script_it_allows(self) -> None:
        outside = self.repo.tmp / "elsewhere"
        outside.mkdir()
        self.assertEqual(self.answer(outside), {"decision": "allow"})
        os.remove(self.p / GUARD)
        self.assertEqual(self.answer(self.p), {"decision": "allow"})


@unittest.skipUnless(hasattr(os, "killpg"), "the hook runs on POSIX only")
class StopChecksTests(unittest.TestCase):
    """The Stop checks' `--format antigravity`: hold with "continue", otherwise "allow"."""

    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path
        self.repo.kit("init", "--level", "light", "--tools", "antigravity")
        (self.p / "flag").write_text("0\n")
        cfg = self.p / ".agent-workflow/config.json"
        check = {"name": "tests", "timeout_seconds": 20,
                 "command": "python3 -c \"import sys; sys.exit(int(open('flag').read()))\""}
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "stop_checks": [check]}))
        run("git", "add", "-A", cwd=self.p)
        run("git", "commit", "-qm", "init", cwd=self.p)
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)

    def tearDown(self) -> None:
        self.repo.close()

    def hook(self, mode: str, payload: dict) -> dict:
        base = {"conversationId": "conv-1", "cwd": str(self.p), "workspacePaths": [str(self.p)]}
        out = run(sys.executable, str(self.p / STOP), mode, "--format", "antigravity",
                  stdin=json.dumps({**base, **payload}))
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = out.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1, f"stdout must hold the answer alone: {out.stdout!r}")
        return json.loads(lines[0])

    def baseline(self) -> dict:
        return self.hook("baseline", {"hookEventName": "PreToolUse",
                                      "toolCall": {"name": "edit_file", "args": {"Path": "flag"}}})

    def stop(self, continuation: bool = False) -> dict:
        return self.hook("stop", {"hookEventName": "Stop", "fullyIdle": True,
                                  "terminationReason": "NO_TOOL_CALL", "continuationActive": continuation})

    def test_a_check_broken_after_passing_holds_the_session_once(self) -> None:
        self.assertEqual(self.baseline(), {"decision": "allow"})
        (self.p / "flag").write_text("1\n")
        held = self.stop()
        self.assertEqual(held["decision"], "continue")
        self.assertIn("exit 1", held["reason"])  # the check's record: its command, status and last lines
        self.assertEqual(self.stop()["decision"], "allow")  # once only

    def test_a_continuation_turn_is_never_held(self) -> None:
        self.baseline()
        (self.p / "flag").write_text("1\n")
        self.assertEqual(self.stop(continuation=True)["decision"], "allow")

    def test_a_passing_check_lets_the_session_stop(self) -> None:
        self.baseline()
        (self.p / "flag").write_text("0\n\n")
        self.assertEqual(self.stop(), {"decision": "allow"})

    def test_a_stop_the_user_or_an_error_caused_is_never_held(self) -> None:
        self.baseline()
        (self.p / "flag").write_text("1\n")
        for reason in ("USER_CANCELED", "ERROR", "MAX_INVOCATIONS"):
            answer = self.hook("stop", {"hookEventName": "Stop", "fullyIdle": True,
                                        "terminationReason": reason, "continuationActive": False})
            self.assertEqual(answer, {"decision": "allow"}, reason)
        busy = self.hook("stop", {"hookEventName": "Stop", "fullyIdle": False,
                                  "terminationReason": "NO_TOOL_CALL", "continuationActive": False})
        self.assertEqual(busy, {"decision": "allow"})
        self.assertEqual(self.stop()["decision"], "continue")  # the break still holds a normal stop

    def test_garbage_input_is_allowed_with_a_decision(self) -> None:
        out = run(sys.executable, str(self.p / STOP), "stop", "--format", "antigravity", stdin="nope")
        self.assertEqual((out.returncode, json.loads(out.stdout)), (0, {"decision": "allow"}))


if __name__ == "__main__":
    unittest.main()
