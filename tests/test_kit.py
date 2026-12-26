"""Tests for the workflow kit: init, status, sync, the workflow check and the branch guard.

    python3 -m unittest discover -s tests

Standard library only. Each test works in a fresh temporary git repository.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "workflow"


def run(*args: str, cwd: Path | None = None, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), cwd=cwd, input=stdin, capture_output=True, text=True)


# The kit's own files in the old layout (.claude/) and their paths in the new one (.agent-workflow/).
OLD_TO_NEW = {
    ".claude/hooks/guard-default-branch.py": ".agent-workflow/hooks/guard-default-branch.py",
    ".claude/hooks/stop-checks.py": ".agent-workflow/hooks/stop-checks.py",
    ".claude/workflow/check.py": ".agent-workflow/check.py",
    ".claude/workflow/gc.py": ".agent-workflow/gc.py",
    ".claude/review-checklists.md": ".agent-workflow/review-checklists.md",
}


def make_old_layout(p: Path) -> None:
    """Turn a repository the kit just set up into the old layout an earlier kit wrote: the lock, the
    config, the scripts and the checklists back in .claude/, the lock's keys and the hook commands
    naming the old paths, and no ask rule. The files keep today's contents."""
    new_to_old = {new: old for old, new in OLD_TO_NEW.items()}
    for new, old in new_to_old.items():
        if (p / new).exists():
            (p / old).parent.mkdir(parents=True, exist_ok=True)
            (p / new).rename(p / old)
    lock = json.loads((p / ".agent-workflow/lock.json").read_text())
    lock["files"] = {new_to_old.get(k, k): v for k, v in lock["files"].items()}
    lock["excluded"] = [new_to_old.get(k, k) for k in lock["excluded"]]
    (p / ".claude/workflow.lock.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
    (p / ".agent-workflow/config.json").rename(p / ".claude/workflow.json")
    shutil.rmtree(p / ".agent-workflow")
    settings = json.loads((p / ".claude/settings.json").read_text().replace(".agent-workflow/hooks/",
                                                                           ".claude/hooks/"))
    settings["permissions"].pop("ask", None)
    (p / ".claude/settings.json").write_text(json.dumps(settings, indent=2) + "\n")


class Repo:
    """A temporary git repository, and optionally a private copy of the plugin to modify."""

    def __init__(self, own_kit: bool = False) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.path = self.tmp / "repo"
        self.path.mkdir()
        run("git", "init", "-q", "-b", "main", cwd=self.path)
        run("git", "config", "user.email", "t@example.com", cwd=self.path)
        run("git", "config", "user.name", "t", cwd=self.path)
        self.plugin = PLUGIN
        if own_kit:
            self.plugin = self.tmp / "plugin"
            shutil.copytree(PLUGIN, self.plugin)

    def kit(self, *args: str) -> subprocess.CompletedProcess:
        if args and args[0] == "sync" and "--hooks-dir" not in args:
            # Never compare against the user's own installed workspace guard.
            args = (*args, "--hooks-dir", str(self.tmp / "no-user-hooks"))
        return run(sys.executable, str(self.plugin / "bin" / "workflow-kit"), *args,
                   "--target", str(self.path))

    def check(self) -> subprocess.CompletedProcess:
        return run(sys.executable, str(self.path / ".agent-workflow/check.py"),
                   "--root", str(self.path))

    def close(self) -> None:
        shutil.rmtree(self.tmp)


class InitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()

    def tearDown(self) -> None:
        self.repo.close()

    def test_light_writes_its_files_and_passes_the_check(self) -> None:
        out = self.repo.kit("init", "--level", "light")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        p = self.repo.path
        for f in ("CLAUDE.md", ".claude/agents/reviewer.md", ".agent-workflow/review-checklists.md",
                  ".claude/agents/explore.md", ".claude/skills/checkpoint/SKILL.md", ".claude/skills/handoff/SKILL.md",
                  ".agent-workflow/check.py",
                  ".agent-workflow/hooks/guard-default-branch.py", "docs/decisions.md"):
            self.assertTrue((p / f).exists(), f)
        self.assertFalse((p / ".claude/agents/planner.md").exists())
        self.assertNotIn("{{TODAY}}", (p / "docs/decisions.md").read_text())
        lock = json.loads((p / ".agent-workflow/lock.json").read_text())
        self.assertEqual(lock["level"], "light")
        self.assertIn(".claude/agents/reviewer.md", lock["files"])
        self.assertNotIn("CLAUDE.md", lock["files"])  # seeded files are not tracked
        check = self.repo.check()
        self.assertEqual(check.returncode, 0, check.stdout)

    def test_full_adds_orchestration_and_passes_the_check(self) -> None:
        self.assertEqual(self.repo.kit("init", "--level", "full").returncode, 0)
        p = self.repo.path
        for f in (".claude/agents/planner.md", ".claude/agents/architect.md",
                  ".claude/agents/executor.md", ".claude/skills/parallel-work/SKILL.md",
                  "docs/plans/README.md", "docs/plans/_template.md"):
            self.assertTrue((p / f).exists(), f)
        self.assertIn("Orchestration and delegation", (p / "CLAUDE.md").read_text())
        check = self.repo.check()
        self.assertEqual(check.returncode, 0, check.stdout)

    def test_existing_claude_md_and_settings_are_kept(self) -> None:
        p = self.repo.path
        (p / "CLAUDE.md").write_text("# Mine\n")
        (p / ".claude").mkdir()
        (p / ".claude/settings.json").write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]}}))
        self.assertEqual(self.repo.kit("init", "--level", "light").returncode, 0)
        self.assertEqual((p / "CLAUDE.md").read_text(), "# Mine\n")
        settings = json.loads((p / ".claude/settings.json").read_text())
        self.assertEqual(settings["permissions"]["allow"], ["Bash(ls)"])
        self.assertIn("guard-default-branch.py", json.dumps(settings["hooks"]))
        self.repo.kit("init", "--level", "light", "--force")  # wiring the hooks twice adds nothing
        settings = json.loads((p / ".claude/settings.json").read_text())
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 2)  # the guard and the Stop baseline
        self.assertEqual(len(settings["hooks"]["Stop"]), 1)

    def test_an_existing_different_managed_file_is_a_conflict(self) -> None:
        p = self.repo.path
        (p / ".claude/agents").mkdir(parents=True)
        (p / ".claude/agents/reviewer.md").write_text("mine\n")
        out = self.repo.kit("init", "--level", "light")
        self.assertEqual(out.returncode, 1)
        self.assertIn("CONFLICT .claude/agents/reviewer.md", out.stdout)
        self.assertEqual((p / ".claude/agents/reviewer.md").read_text(), "mine\n")

    def test_invalid_settings_stop_init_before_anything_is_written(self) -> None:
        p = self.repo.path
        (p / ".claude").mkdir()
        (p / ".claude/settings.json").write_text("{not json")
        out = self.repo.kit("init", "--level", "light")
        self.assertNotEqual(out.returncode, 0)
        self.assertFalse((p / "CLAUDE.md").exists())
        self.assertFalse((p / ".agent-workflow/lock.json").exists())

    def test_init_twice_is_refused(self) -> None:
        self.repo.kit("init", "--level", "light")
        self.assertEqual(self.repo.kit("init", "--level", "light").returncode, 1)


class SyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(own_kit=True)
        self.repo.kit("init", "--level", "light")
        self.kit_files = self.repo.plugin / "kit" / "files"

    def tearDown(self) -> None:
        self.repo.close()

    def status(self) -> dict[str, str]:
        lines = self.repo.kit("status").stdout.splitlines()[1:]
        return {line[14:]: line[:13].strip() for line in lines}

    def test_fresh_install_is_current(self) -> None:
        self.assertEqual(set(self.status().values()), {"current"})

    def test_kit_update_is_applied_to_an_unedited_file(self) -> None:
        f = ".agent-workflow/review-checklists.md"
        with open(self.kit_files / f, "a") as fh:
            fh.write("\nNew kit rule.\n")
        self.assertEqual(self.status()[f], "kit updated")
        self.repo.kit("sync")  # dry run writes nothing
        self.assertNotIn("New kit rule.", (self.repo.path / f).read_text())
        self.repo.kit("sync", "--apply")
        self.assertIn("New kit rule.", (self.repo.path / f).read_text())
        self.assertEqual(self.status()[f], "current")

    def test_local_edit_is_kept_and_a_double_change_is_only_reported(self) -> None:
        f = ".agent-workflow/review-checklists.md"
        with open(self.repo.path / f, "a") as fh:
            fh.write("\nLocal rule.\n")
        self.assertEqual(self.status()[f], "edited here")
        with open(self.kit_files / f, "a") as fh:
            fh.write("\nNew kit rule.\n")
        self.assertEqual(self.status()[f], "both changed")
        out = self.repo.kit("sync", "--apply")
        self.assertIn("REVIEW", out.stdout)
        text = (self.repo.path / f).read_text()
        self.assertIn("Local rule.", text)
        self.assertNotIn("New kit rule.", text)

    def test_a_hand_merged_double_change_is_cleared_by_resolve(self) -> None:
        f = ".agent-workflow/review-checklists.md"
        with open(self.repo.path / f, "a") as fh:
            fh.write("\nLocal rule.\n")
        with open(self.kit_files / f, "a") as fh:
            fh.write("\nNew kit rule.\n")
        with open(self.repo.path / f, "a") as fh:  # the hand merge keeps both
            fh.write("\nNew kit rule.\n")
        self.assertEqual(self.status()[f], "both changed")
        self.assertEqual(self.repo.kit("resolve", f).returncode, 0)
        self.assertEqual(self.status()[f], "edited here")
        self.assertEqual(self.repo.kit("sync", "--apply").returncode, 0)

    def test_an_init_conflict_is_cleared_by_resolve(self) -> None:
        repo = Repo(own_kit=True)
        try:
            (repo.path / ".claude/agents").mkdir(parents=True)
            (repo.path / ".claude/agents/reviewer.md").write_text("mine\n")
            repo.kit("init", "--level", "light")
            out = repo.kit("sync", "--apply")
            self.assertEqual(out.returncode, 1)
            self.assertIn("REVIEW", out.stdout)
            repo.kit("resolve", ".claude/agents/reviewer.md")
            self.assertEqual(repo.kit("sync", "--apply").returncode, 0)
            self.assertEqual((repo.path / ".claude/agents/reviewer.md").read_text(), "mine\n")
        finally:
            repo.close()

    def test_taking_the_kits_copy_by_hand_refreshes_the_lock(self) -> None:
        f = ".agent-workflow/review-checklists.md"
        with open(self.repo.path / f, "a") as fh:
            fh.write("\nLocal rule.\n")
        with open(self.kit_files / f, "a") as fh:
            fh.write("\nNew kit rule.\n")
        shutil.copy(self.kit_files / f, self.repo.path / f)
        self.repo.kit("sync", "--apply")
        with open(self.repo.path / f, "a") as fh:
            fh.write("\nAnother local rule.\n")
        self.assertEqual(self.status()[f], "edited here")

    def test_deleted_seeded_files_stay_deleted_and_excluded_files_are_left_alone(self) -> None:
        (self.repo.path / "docs/decisions/process.md").unlink()
        (self.repo.path / ".claude/agents/explore.md").unlink()
        self.repo.kit("exclude", ".claude/agents/explore.md")
        self.repo.kit("sync", "--apply")
        self.assertFalse((self.repo.path / "docs/decisions/process.md").exists())
        self.assertFalse((self.repo.path / ".claude/agents/explore.md").exists())
        self.assertEqual(self.status()[".claude/agents/explore.md"], "excluded")

    def test_a_deleted_managed_file_is_restored(self) -> None:
        (self.repo.path / ".claude/agents/explore.md").unlink()
        self.assertEqual(self.status()[".claude/agents/explore.md"], "missing")
        self.repo.kit("sync", "--apply")
        self.assertTrue((self.repo.path / ".claude/agents/explore.md").exists())

    def test_crlf_checkouts_are_not_edits(self) -> None:
        f = self.repo.path / ".claude/agents/reviewer.md"
        f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.status()[".claude/agents/reviewer.md"], "current")

    def test_executable_bit_is_kept_on_update(self) -> None:
        f = ".agent-workflow/hooks/guard-default-branch.py"
        with open(self.kit_files / f, "a") as fh:
            fh.write("\n# update\n")
        self.repo.kit("sync", "--apply")
        self.assertTrue(os.access(self.repo.path / f, os.X_OK))

    def test_sync_widens_an_old_guard_matcher_to_bash(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["hooks"]["PreToolUse"][0]["matcher"] = "Edit|Write|NotebookEdit"
        path.write_text(json.dumps(settings))
        self.assertIn("would merge", self.repo.kit("sync").stdout)
        self.assertEqual(json.loads(path.read_text())["hooks"]["PreToolUse"][0]["matcher"],
                         "Edit|Write|NotebookEdit")  # the dry run wrote nothing
        self.assertEqual(self.repo.kit("sync", "--apply").returncode, 0)
        self.assertEqual(json.loads(path.read_text())["hooks"]["PreToolUse"][0]["matcher"],
                         "Edit|Write|NotebookEdit|Bash")

    def test_widening_never_puts_the_repos_own_hooks_on_bash(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        group = settings["hooks"]["PreToolUse"][0]
        group["matcher"] = "Edit|Write|NotebookEdit"
        own = {"type": "command", "command": "python3 .claude/hooks/own-check.py"}
        group["hooks"].append(own)
        path.write_text(json.dumps(settings))
        self.repo.kit("sync", "--apply")
        pre = json.loads(path.read_text())["hooks"]["PreToolUse"]
        by_matcher = {g["matcher"]: [h["command"] for h in g["hooks"]] for g in pre
                      if "stop-checks.py" not in json.dumps(g)}
        self.assertEqual(by_matcher["Edit|Write|NotebookEdit"], [own["command"]])
        self.assertEqual(len(by_matcher["Edit|Write|NotebookEdit|Bash"]), 1)
        self.assertIn("guard-default-branch.py", by_matcher["Edit|Write|NotebookEdit|Bash"][0])
        self.repo.kit("sync", "--apply")  # a second sync changes nothing
        self.assertEqual(json.loads(path.read_text())["hooks"]["PreToolUse"], pre)

    def test_a_hand_changed_guard_matcher_is_reported_not_rewritten(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["hooks"]["PreToolUse"][0]["matcher"] = "Edit|MultiEdit"
        path.write_text(json.dumps(settings))
        self.assertIn("REVIEW    .claude/settings.json", self.repo.kit("sync", "--apply").stdout)
        self.assertEqual(json.loads(path.read_text())["hooks"]["PreToolUse"][0]["matcher"],
                         "Edit|MultiEdit")

    def hooks(self) -> dict:
        return json.loads((self.repo.path / ".claude/settings.json").read_text())["hooks"]

    def commands(self, event: str) -> list:
        return [h["command"] for g in self.hooks().get(event, []) for h in g.get("hooks", [])]

    def test_init_wires_the_stop_checks_and_sync_keeps_them_once(self) -> None:
        self.assertEqual(sum("stop-checks.py" in c and c.endswith(" baseline")
                             for c in self.commands("PreToolUse")), 1)
        self.assertEqual(sum(c.endswith(" stop") for c in self.commands("Stop")), 1)
        before = self.hooks()
        self.repo.kit("sync", "--apply")
        self.assertEqual(self.hooks(), before)

    def test_the_repos_own_stop_hook_survives(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["hooks"]["Stop"].append({"hooks": [{"type": "command", "command": "echo mine"}]})
        path.write_text(json.dumps(settings))
        self.repo.kit("sync", "--apply")
        self.assertIn("echo mine", self.commands("Stop"))
        self.assertEqual(len(self.commands("Stop")), 2)

    def test_a_hand_changed_stop_hook_is_reported_not_rewritten(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["hooks"]["Stop"][0]["hooks"][0]["command"] = "python3 .agent-workflow/hooks/stop-checks.py stop"
        path.write_text(json.dumps(settings))
        out = self.repo.kit("sync", "--apply").stdout
        self.assertIn("REVIEW    .claude/settings.json: the Stop checks' Stop hook", out)
        self.assertEqual(self.commands("Stop"), ["python3 .agent-workflow/hooks/stop-checks.py stop"])

    def test_an_old_guard_command_moves_to_the_form_that_survives_a_missing_script(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        old = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/guard-default-branch.py"'
        settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = old
        path.write_text(json.dumps(settings))
        self.assertIn("branch guard hook now runs the kit's current command", self.repo.kit("sync", "--apply").stdout)
        guard = [c for c in self.commands("PreToolUse") if "guard-default-branch.py" in c]
        self.assertEqual(len(guard), 1)
        self.assertIn('[ -f "$f" ] || exit 0', guard[0])

    def test_wired_commands_exit_0_when_their_script_is_missing(self) -> None:
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo.path)}
        for f in (".agent-workflow/hooks/guard-default-branch.py", ".agent-workflow/hooks/stop-checks.py"):
            (self.repo.path / f).unlink()
        for command in self.commands("PreToolUse") + self.commands("Stop"):
            result = subprocess.run(["sh", "-c", command], input="{}", capture_output=True,
                                    text=True, env=env)
            self.assertEqual(result.returncode, 0, command)

    def test_an_excluded_hook_is_unwired_and_stays_unwired(self) -> None:
        for f in (".agent-workflow/hooks/guard-default-branch.py", ".agent-workflow/hooks/stop-checks.py"):
            (self.repo.path / f).unlink()
            self.assertIn("sync --apply", self.repo.kit("exclude", f).stdout)
        out = self.repo.kit("sync", "--apply").stdout
        self.assertIn("branch guard unwired", out)
        self.assertIn("Stop checks unwired", out)
        hooks = self.hooks()
        self.assertNotIn("guard-default-branch.py", json.dumps(hooks))
        self.assertNotIn("stop-checks.py", json.dumps(hooks))
        self.assertNotIn("Stop", hooks)
        self.repo.kit("sync", "--apply")  # and a later sync does not wire them back
        self.assertEqual(self.hooks(), hooks)

    def test_a_hand_changed_entry_for_an_excluded_guard_is_reported(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = "python3 .agent-workflow/hooks/guard-default-branch.py"
        path.write_text(json.dumps(settings))
        (self.repo.path / ".agent-workflow/hooks/guard-default-branch.py").unlink()
        self.repo.kit("exclude", ".agent-workflow/hooks/guard-default-branch.py")
        out = self.repo.kit("sync", "--apply").stdout
        self.assertIn("REVIEW    .claude/settings.json: the branch guard is excluded", out)

    def deny(self) -> list:
        settings = json.loads((self.repo.path / ".claude/settings.json").read_text())
        return settings.get("permissions", {}).get("deny", [])

    def test_init_adds_the_deny_baseline(self) -> None:
        self.assertIn("Bash(git push --force *)", self.deny())
        self.assertIn("Read(**/.env)", self.deny())

    def test_sync_adds_missing_deny_rules_once_and_keeps_the_repos_own(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["permissions"]["deny"] = ["Bash(curl *)", "Bash(sudo *)"]
        path.write_text(json.dumps(settings))
        self.assertIn("would merge .claude/settings.json (deny rules added",
                      self.repo.kit("sync").stdout)
        self.repo.kit("sync", "--apply")
        deny = self.deny()
        self.assertEqual(deny[:2], ["Bash(curl *)", "Bash(sudo *)"])
        self.assertEqual(deny.count("Bash(sudo *)"), 1)
        self.assertIn("Bash(git push -f *)", deny)
        self.repo.kit("sync", "--apply")
        self.assertEqual(self.deny(), deny)  # a second sync changes nothing

    def test_an_opted_out_deny_rule_is_not_restored(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["permissions"]["deny"].remove("Read(**/.env)")
        path.write_text(json.dumps(settings))
        cfg = self.repo.path / ".agent-workflow/config.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()),
                                   "permissions_deny_opt_out": ["Read(**/.env)"]}))
        self.repo.kit("sync", "--apply")
        self.assertNotIn("Read(**/.env)", self.deny())
        self.assertIn("Read(**/.env.local)", self.deny())

    def test_init_leaves_env_templates_readable(self) -> None:
        deny = self.deny()
        self.assertIn("Read(**/.env.*.local)", deny)
        self.assertNotIn("Read(**/.env.*)", deny)  # would also hide .env.example

    def test_sync_removes_a_retired_deny_rule_and_keeps_the_rest(self) -> None:
        path = self.repo.path / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["permissions"]["deny"] = ["Bash(curl *)", "Read(**/.env.*)", "Bash(sudo *)"]
        path.write_text(json.dumps(settings))
        dry = self.repo.kit("sync").stdout
        self.assertIn("would merge .claude/settings.json (retired deny rules removed: "
                      "Read(**/.env.*)", dry)
        self.assertIn("Read(**/.env.*)", self.deny())  # a dry run writes nothing
        self.repo.kit("sync", "--apply")
        deny = self.deny()
        self.assertNotIn("Read(**/.env.*)", deny)
        self.assertEqual(deny[:2], ["Bash(curl *)", "Bash(sudo *)"])
        self.assertIn("Read(**/.env.production)", deny)
        self.repo.kit("sync", "--apply")
        self.assertEqual(self.deny(), deny)  # a second sync changes nothing

    def test_a_level_downgrade_is_refused(self) -> None:
        self.repo.kit("sync", "--level", "full", "--apply")
        self.assertNotEqual(self.repo.kit("sync", "--level", "light").returncode, 0)

    def test_moving_up_to_full_adds_its_files_but_keeps_claude_md(self) -> None:
        before = (self.repo.path / "CLAUDE.md").read_text()
        out = self.repo.kit("sync", "--level", "full", "--apply")
        self.assertIn("NOTE", out.stdout)
        self.assertTrue((self.repo.path / ".claude/agents/planner.md").exists())
        self.assertTrue((self.repo.path / "docs/plans/README.md").exists())
        self.assertEqual((self.repo.path / "CLAUDE.md").read_text(), before)
        lock = json.loads((self.repo.path / ".agent-workflow/lock.json").read_text())
        self.assertEqual(lock["level"], "full")


class CheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()
        self.repo.kit("init", "--level", "full")
        self.p = self.repo.path

    def tearDown(self) -> None:
        self.repo.close()

    def failures(self) -> str:
        out = self.repo.check()
        self.assertEqual(out.returncode, 1, "expected the check to fail")
        return out.stdout

    def set_stop_checks(self, value) -> None:
        f = self.p / ".agent-workflow/config.json"
        f.write_text(json.dumps({**json.loads(f.read_text()), "stop_checks": value}))

    def test_good_stop_checks_pass(self) -> None:
        self.set_stop_checks([{"name": "tests", "command": "python3 -m unittest", "timeout_seconds": 60},
                              {"name": "lint", "command": "ruff check .", "timeout_seconds": 60}])
        out = self.repo.check()
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_bad_stop_checks_fail(self) -> None:
        for value, message in (([], "non-empty list"),
                               ([{"name": "t"}], "non-empty 'command'"),
                               ([{"name": "t", "command": "x", "timeout_seconds": 0}], "positive"),
                               ([{"name": "t", "command": "x", "timeout_seconds": 61}], "over 60s"),
                               ([{"name": "a", "command": "x", "timeout_seconds": 60},
                                 {"name": "b", "command": "y", "timeout_seconds": 60},
                                 {"name": "c", "command": "z", "timeout_seconds": 1}], "over the 120s cap")):
            self.set_stop_checks(value)
            self.assertIn(message, self.failures())

    def test_oversized_claude_md_fails(self) -> None:
        (self.p / "CLAUDE.md").write_text("x" * 15000)
        self.assertIn("CLAUDE.md", self.failures())

    def test_a_skill_nothing_names_fails(self) -> None:
        (self.p / ".claude/skills/ghost").mkdir()
        (self.p / ".claude/skills/ghost/SKILL.md").write_text("---\nname: ghost\ndescription: x\n---\n")
        self.assertIn("ghost: not named", self.failures())

    def test_an_entry_without_a_status_fails(self) -> None:
        f = self.p / "docs/decisions/process.md"
        f.write_text(f.read_text().replace("**Status:** live, indexed\n", ""))
        self.assertIn("valid `**Status:**`", self.failures())

    def test_an_index_line_without_an_entry_fails(self) -> None:
        f = self.p / "docs/decisions.md"
        f.write_text(f.read_text() + "- 2020-01-01 — A decision with no entry\n")
        self.assertIn("index line 2020-01-01", self.failures())

    def test_a_closed_plan_in_the_active_list_fails(self) -> None:
        (self.p / "docs/plans/2020-01-01-x.md").write_text("# X\n\n- **Status:** Done\n")
        readme = self.p / "docs/plans/README.md"
        readme.write_text(readme.read_text().replace(
            "## Lifecycle", "- `2020-01-01-x.md` — x\n\n## Lifecycle"))
        self.assertIn("listed as active", self.failures())

    def test_a_malformed_index_line_fails(self) -> None:
        f = self.p / "docs/decisions.md"
        f.write_text(f.read_text() + "- 2020-01-01 - hyphen instead of a dash\n")
        self.assertIn("not in `- YYYY-MM-DD", self.failures())

    def test_a_theme_file_nothing_names_fails(self) -> None:
        (self.p / "docs/decisions/orphan.md").write_text("# Orphan\n")
        self.assertIn("orphan.md is not named", self.failures())

    def test_an_oversized_theme_file_fails_and_the_archive_is_ignored(self) -> None:
        theme = self.p / "docs/decisions/process.md"
        theme.write_text(theme.read_text() + "\n" + "x" * 41000 + "\n")
        self.assertIn("process.md is", self.failures())
        self.assertIn("over 40960", self.failures())
        # Moving the bulk to the archive passes: the archive is not checked or named.
        archive = self.p / "docs/decisions/archive"
        archive.mkdir()
        (archive / "process.md").write_text("x" * 100000 + "\n## 2020-01-01 — no status line\n")
        theme.write_text(theme.read_text().replace("x" * 41000 + "\n", ""))
        self.assertEqual(self.repo.check().returncode, 0, self.repo.check().stdout)

    def test_the_theme_cap_is_off_when_unset(self) -> None:
        cfg = self.p / ".agent-workflow/config.json"
        cfg.write_text(json.dumps({k: v for k, v in json.loads(cfg.read_text()).items()
                                   if k != "decisions_theme_max_bytes"}))
        theme = self.p / "docs/decisions/process.md"
        theme.write_text(theme.read_text() + "\n" + "x" * 41000 + "\n")
        self.assertEqual(self.repo.check().returncode, 0, self.repo.check().stdout)

    def test_an_open_plan_missing_from_the_list_fails(self) -> None:
        (self.p / "docs/plans/2020-01-01-x.md").write_text("# X\n\n- **Status:** Draft\n")
        self.assertIn("missing from the active list", self.failures())

    def test_a_claim_under_another_dates_line_passes(self) -> None:
        f = self.p / "docs/decisions/process.md"
        f.write_text(f.read_text() + "\n---\n\n## 2019-01-01 — Older\n\n"
                     "**Status:** live, indexed — under the " + self.today() + " line\n")
        self.assertEqual(self.repo.check().returncode, 0, self.repo.check().stdout)

    def today(self) -> str:
        import re
        return re.search(r"^- (\d{4}-\d{2}-\d{2}) —", (self.p / "docs/decisions.md").read_text(),
                         re.M).group(1)

    def test_skill_header_variants_pass(self) -> None:
        f = self.p / ".claude/skills/checkpoint/SKILL.md"
        text = f.read_text().replace("name: checkpoint", 'name: "checkpoint"')
        f.write_bytes(("\ufeff" + text).replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(self.repo.check().returncode, 0, self.repo.check().stdout)

    def test_a_bad_rule_header_fails(self) -> None:
        self.assertEqual(self.repo.check().returncode, 0, self.repo.check().stdout)
        (self.p / ".claude/rules").mkdir(exist_ok=True)
        (self.p / ".claude/rules/x.md").write_text("---\npaths:\n  - src/**\n---\n")
        self.assertIn("rules: x.md", self.failures())


class GuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()
        self.repo.kit("init", "--level", "light")
        self.p = self.repo.path
        self.guard = self.p / ".agent-workflow/hooks/guard-default-branch.py"

    def tearDown(self) -> None:
        self.repo.close()

    def edit(self, relative: str) -> int:
        payload = json.dumps({"tool_input": {"file_path": str(self.p / relative)}})
        return run(sys.executable, str(self.guard), stdin=payload).returncode

    def test_blocks_edits_on_main_and_allows_them_on_a_branch(self) -> None:
        run("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=self.p)
        self.assertEqual(self.edit("src/a.py"), 2)
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        self.assertEqual(self.edit("src/a.py"), 0)

    def test_notebook_edits_on_main_are_blocked(self) -> None:
        run("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=self.p)
        payload = json.dumps({"tool_input": {"notebook_path": str(self.p / "n.ipynb")}})
        self.assertEqual(run(sys.executable, str(self.guard), stdin=payload).returncode, 2)

    def test_garbage_input_fails_open(self) -> None:
        self.assertEqual(run(sys.executable, str(self.guard), stdin="not json").returncode, 0)

    def test_exempt_directories_and_outside_files_pass(self) -> None:
        run("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=self.p)
        cfg = self.p / ".agent-workflow/config.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "branch_guard_exempt": ["scratch"]}))
        self.assertEqual(self.edit("scratch/notes.md"), 0)
        payload = json.dumps({"tool_input": {"file_path": "/tmp/elsewhere.txt"}})
        self.assertEqual(run(sys.executable, str(self.guard), stdin=payload).returncode, 0)

    def bash(self, command: str, cwd: Path | None = None) -> int:
        payload = json.dumps({"tool_name": "Bash", "cwd": str(cwd or self.p),
                              "tool_input": {"command": command}})
        return run(sys.executable, str(self.guard), stdin=payload).returncode

    def test_shell_commits_on_main_are_blocked_and_allowed_on_a_branch(self) -> None:
        run("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=self.p)
        for command in ('git commit -m "x"', "git add a.py && git commit -qm x",
                        "GIT_AUTHOR_NAME=me git commit -m x", f"git -C {self.p} commit -m x",
                        f"cd {self.p} && git commit -am x"):
            self.assertEqual(self.bash(command), 2, command)
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        self.assertEqual(self.bash('git commit -m "x"'), 0)

    def test_pushes_that_update_the_default_branch_are_blocked(self) -> None:
        run("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=self.p)
        self.assertEqual(self.bash("git push"), 2)            # bare push from main
        self.assertEqual(self.bash("git push origin main"), 2)
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        self.assertEqual(self.bash("git push -u origin feature"), 0)
        self.assertEqual(self.bash("git push"), 0)            # bare push from a branch
        for command in ("git push origin HEAD:main", "git push origin +feature:refs/heads/master",
                        "git push --force origin main"):
            self.assertEqual(self.bash(command), 2, command)

    def test_other_shell_commands_and_other_repos_pass(self) -> None:
        run("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=self.p)
        for command in ("npm test", "git status && git log -1", "echo 'git commit' > notes.txt",
                        "git commit-tree HEAD^{tree} -m x", "git push --tags"):
            self.assertEqual(self.bash(command), 0, command)
        other = Path(tempfile.mkdtemp())
        try:
            run("git", "init", "-q", "-b", "main", cwd=other)
            self.assertEqual(self.bash("git commit -m x", cwd=other), 0)
            self.assertEqual(self.bash(f"git -C {other} commit -m x"), 0)
        finally:
            shutil.rmtree(other)

    def test_unparseable_commands_fail_open(self) -> None:
        run("git", "commit", "-q", "--allow-empty", "-m", "init", cwd=self.p)
        self.assertEqual(self.bash("git commit -m 'unterminated"), 0)


class WorkspaceGuardTests(unittest.TestCase):
    """The guard with --workspace: a session started in a folder that holds several repositories."""

    def setUp(self) -> None:
        self.ws = Path(tempfile.mkdtemp())
        self.guard = PLUGIN / "kit/files/.agent-workflow/hooks/guard-default-branch.py"
        self.app_a = self.kit_repo("app-a", "master")
        self.app_b = self.kit_repo("app-b", "main")
        self.notes = self.ws / "notes-repo"  # a repository without the kit, used on main by design
        self.notes.mkdir()
        run("git", "init", "-q", "-b", "main", cwd=self.notes)
        run("git", "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q",
            "--allow-empty", "-m", "init", cwd=self.notes)

    def tearDown(self) -> None:
        shutil.rmtree(self.ws)

    def kit_repo(self, name: str, branch: str) -> Path:
        p = self.ws / name
        p.mkdir()
        run("git", "init", "-q", "-b", branch, cwd=p)
        run("git", "config", "user.email", "t@example.com", cwd=p)
        run("git", "config", "user.name", "t", cwd=p)
        run(sys.executable, str(PLUGIN / "bin/workflow-kit"), "init", "--level", "light", "--target", str(p))
        run("git", "add", "-A", cwd=p)
        run("git", "commit", "-qm", "init", cwd=p)
        return p

    def call(self, payload: dict, workspace: bool = True) -> int:
        args = [sys.executable, str(self.guard)] + (["--workspace"] if workspace else [])
        return run(*args, stdin=json.dumps({"cwd": str(self.ws), **payload})).returncode

    def edit(self, path: Path) -> int:
        return self.call({"tool_name": "Edit", "tool_input": {"file_path": str(path)}})

    def bash(self, command: str) -> int:
        return self.call({"tool_name": "Bash", "tool_input": {"command": command}})

    def test_the_table_in_the_plan(self) -> None:
        self.assertEqual(self.edit(self.ws / "CLAUDE.md"), 0)
        self.assertEqual(self.edit(self.app_a / "src/x.ts"), 2)
        wt = self.app_a / ".claude/worktrees/fix-y"
        run("git", "worktree", "add", "-q", "-b", "fix-y", str(wt), cwd=self.app_a)
        self.assertEqual(self.edit(wt / "src/x.ts"), 0)
        self.assertEqual(self.bash("git -C app-a commit -m x"), 2)
        self.assertEqual(self.bash("cd app-b && git commit -m x"), 2)
        self.assertEqual(self.bash("git -C app-b push origin main"), 2)
        self.assertEqual(self.edit(self.notes / "a.md"), 0)
        self.assertEqual(self.bash("git -C notes-repo commit -m x"), 0)
        cfg = self.app_a / ".agent-workflow/config.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "branch_guard_exempt": ["scratch"]}))
        self.assertEqual(self.edit(self.app_a / "scratch/n.md"), 0)

    def test_a_repo_that_excluded_the_guard_stays_opted_out(self) -> None:
        run(sys.executable, str(PLUGIN / "bin/workflow-kit"), "exclude",
            ".agent-workflow/hooks/guard-default-branch.py", "--target", str(self.app_b))
        self.assertEqual(self.edit(self.app_b / "a.py"), 0)

    def test_a_kit_repo_that_does_not_wire_the_guard_passes(self) -> None:
        (self.app_b / ".claude/settings.json").write_text("{}")
        self.assertEqual(self.edit(self.app_b / "a.py"), 0)

    def test_a_command_from_a_subfolder_of_the_main_checkout(self) -> None:
        (self.app_a / "src").mkdir()
        self.assertEqual(self.call({"tool_name": "Bash", "cwd": str(self.app_a / "src"),
                                    "tool_input": {"command": "git commit -m x"}}), 2)

    def test_folders_outside_any_repository_and_bad_input_pass(self) -> None:
        self.assertEqual(self.edit(self.ws / "loose/new/file.txt"), 0)
        self.assertEqual(self.bash("ls && git status"), 0)
        self.assertEqual(run(sys.executable, str(self.guard), "--workspace", stdin="nope").returncode, 0)

    def test_without_the_flag_it_guards_only_its_own_repo(self) -> None:
        # The kit's copy lives in no repository here, so repository mode protects nothing.
        self.assertEqual(self.call({"tool_name": "Edit",
                                    "tool_input": {"file_path": str(self.app_a / "x")}}, workspace=False), 0)

    # --- install-workspace-guard and check-workspace-guard ---

    def kit(self, *args: str) -> subprocess.CompletedProcess:
        return run(sys.executable, str(PLUGIN / "bin/workflow-kit"), *args,
                   "--settings", str(self.ws / "user/settings.json"), "--hooks-dir", str(self.ws / "user/hooks"))

    def test_install_adds_one_entry_keeps_the_rest_and_backs_up(self) -> None:
        settings = self.ws / "user/settings.json"
        settings.parent.mkdir()
        original = {"env": {"TOKEN": "secret-value"}, "hooks": {"Stop": [{"hooks": [{"type": "command",
                    "command": "SECRET=abc mine"}]}]}, "permissions": {"deny": ["Bash(sudo *)"]}}
        settings.write_text(json.dumps(original))
        self.assertEqual(self.kit("check-workspace-guard").returncode, 1)
        out = self.kit("install-workspace-guard")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("secret-value", out.stdout)
        self.assertNotIn("SECRET=abc", out.stdout)
        self.assertIn("--workspace", out.stdout)
        after = json.loads(settings.read_text())
        self.assertEqual(after["env"], original["env"])
        self.assertEqual(after["hooks"]["Stop"], original["hooks"]["Stop"])
        self.assertEqual(after["permissions"], original["permissions"])
        self.assertEqual(len(after["hooks"]["PreToolUse"]), 1)
        backups = list(settings.parent.glob("settings.json.bak-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(json.loads(backups[0].read_text()), original)
        self.assertEqual(list(settings.parent.glob(".settings-*")), [])  # no temporary file left
        self.assertEqual(self.kit("check-workspace-guard").returncode, 0)
        self.kit("install-workspace-guard")  # idempotent
        self.assertEqual(len(json.loads(settings.read_text())["hooks"]["PreToolUse"]), 1)

    def test_the_installed_guard_blocks_and_a_missing_copy_does_not(self) -> None:
        self.kit("install-workspace-guard")
        command = json.loads((self.ws / "user/settings.json").read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        payload = json.dumps({"cwd": str(self.ws), "tool_name": "Edit",
                              "tool_input": {"file_path": str(self.app_a / "x.py")}})
        self.assertEqual(run("sh", "-c", command, stdin=payload).returncode, 2)
        (self.ws / "user/hooks" / "guard-kit-repos.py").unlink()
        self.assertEqual(run("sh", "-c", command, stdin=payload).returncode, 0)
        out = self.kit("check-workspace-guard")
        self.assertEqual(out.returncode, 1)
        self.assertIn("is missing", out.stdout)

    def test_a_linked_settings_file_stays_a_link(self) -> None:
        real = self.ws / "dotfiles/settings.json"
        real.parent.mkdir()
        real.write_text(json.dumps({"model": "x"}))
        (self.ws / "user").mkdir()
        (self.ws / "user/settings.json").symlink_to(real)
        self.assertEqual(self.kit("install-workspace-guard").returncode, 0)
        self.assertTrue((self.ws / "user/settings.json").is_symlink())
        self.assertIn("PreToolUse", json.loads(real.read_text())["hooks"])

    def test_malformed_hooks_are_refused_without_a_traceback(self) -> None:
        settings = self.ws / "user/settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"hooks": []}))
        out = self.kit("install-workspace-guard")
        self.assertNotEqual(out.returncode, 0)
        self.assertNotIn("Traceback", out.stderr)
        self.assertEqual(json.loads(settings.read_text()), {"hooks": []})

    def test_invalid_user_settings_change_nothing(self) -> None:
        settings = self.ws / "user/settings.json"
        settings.parent.mkdir()
        settings.write_text("{not json")
        self.assertNotEqual(self.kit("install-workspace-guard").returncode, 0)
        self.assertEqual(settings.read_text(), "{not json")
        self.assertFalse((self.ws / "user/hooks").exists())


class GcTests(unittest.TestCase):
    """gc.py on a repository with one branch of every kind."""

    def setUp(self) -> None:
        self.repo = Repo()
        self.repo.kit("init", "--level", "light")
        self.p = self.repo.path
        self.gc = self.p / ".agent-workflow/gc.py"
        g = lambda *a, **kw: run("git", *a, cwd=self.p, **kw)  # noqa: E731
        (self.p / "a.txt").write_text("a\n")
        g("add", "-A")
        g("commit", "-qm", "init")
        # merged: fast-forwarded into main
        g("checkout", "-qb", "merged")
        (self.p / "m.txt").write_text("m\n")
        g("add", "m.txt")
        g("commit", "-qm", "merged work")
        g("checkout", "-q", "main")
        g("merge", "-q", "--ff-only", "merged")
        # squashed: its content landed on main as a different commit
        g("checkout", "-qb", "squashed")
        (self.p / "s.txt").write_text("s\n")
        g("add", "s.txt")
        g("commit", "-qm", "squash me 1")
        (self.p / "s.txt").write_text("s2\n")
        g("commit", "-qam", "squash me 2")
        g("checkout", "-q", "main")
        g("merge", "-q", "--squash", "squashed")
        g("commit", "-qm", "squashed (#1)")
        # stale: unmerged, last commit 30 days ago
        g("checkout", "-qb", "stale")
        (self.p / "old.txt").write_text("old\n")
        g("add", "old.txt")
        old = "2020-01-01T00:00:00"
        subprocess.run(["git", "commit", "-qm", "old idea"], cwd=self.p, check=True,
                       env={**os.environ, "GIT_AUTHOR_DATE": old, "GIT_COMMITTER_DATE": old})
        g("checkout", "-q", "main")
        # active: unmerged, recent
        g("branch", "active")
        g("checkout", "-q", "active")
        (self.p / "new.txt").write_text("new\n")
        g("add", "new.txt")
        g("commit", "-qm", "new idea")
        g("checkout", "-q", "main")
        # worktrees: a clean merged one and a merged one with uncommitted work
        g("branch", "wt-clean", "merged")
        g("branch", "wt-dirty", "merged")
        g("worktree", "add", "-q", ".claude/worktrees/clean", "wt-clean")
        g("worktree", "add", "-q", ".claude/worktrees/dirty", "wt-dirty")
        (self.p / ".claude/worktrees/dirty/scratch.txt").write_text("unsaved\n")

    def tearDown(self) -> None:
        self.repo.close()

    def gc_run(self, *args: str) -> subprocess.CompletedProcess:
        return run(sys.executable, str(self.gc), "--root", str(self.p), *args)

    def lines(self, out: str) -> dict[str, str]:
        rows = {}
        for line in out.splitlines():
            if line.startswith(("safe ", "keep ")):
                parts = line.split()
                cls = "IN DEFAULT" if parts[1] == "IN" else parts[1]
                branch = parts[4] if cls == "IN DEFAULT" else parts[3]
                rows[branch] = f"{parts[0]} {cls}"
        return rows

    def branches(self) -> set[str]:
        out = run("git", "branch", "--format=%(refname:short)", cwd=self.p).stdout
        return set(out.split())

    def test_report_classifies_every_branch_and_changes_nothing(self) -> None:
        before = self.branches()
        result = self.gc_run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.lines(result.stdout), {
            "merged": "safe MERGED", "wt-clean": "safe MERGED", "squashed": "safe IN DEFAULT",
            "wt-dirty": "keep MERGED", "stale": "keep STALE", "active": "keep ACTIVE"})
        self.assertIn("uncommitted changes", result.stdout)
        self.assertEqual(self.branches(), before)
        self.assertEqual(result.stdout.splitlines()[-1],
                         "report only: re-run with --apply to remove the safe ones.")

    def test_apply_removes_only_the_safe_ones(self) -> None:
        result = self.gc_run("--apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.branches(), {"main", "wt-dirty", "stale", "active"})
        self.assertEqual(result.stdout.splitlines()[-1],
                         "removed 3. STALE and ACTIVE branches are the owner's call.")
        self.assertFalse((self.p / ".claude/worktrees/clean").exists())
        self.assertTrue((self.p / ".claude/worktrees/dirty/scratch.txt").exists())

    def test_a_branch_merged_only_on_origin_counts_as_merged(self) -> None:
        g = lambda *a: run("git", *a, cwd=self.p)  # noqa: E731
        g("branch", "late", "active")
        g("update-ref", "refs/remotes/origin/main", "main")
        # origin/main moves on (the PR merged on GitHub); the local main does not
        g("checkout", "-q", "--detach", "main")
        g("merge", "-q", "--no-edit", "late")
        g("update-ref", "refs/remotes/origin/main", "HEAD")
        g("checkout", "-q", "main")
        out = self.gc_run().stdout
        self.assertIn("default branch: origin/main", out)
        self.assertEqual(self.lines(out)["late"], "safe MERGED")
        self.gc_run("--apply")
        self.assertNotIn("late", self.branches())

    def test_prune_missing_refuses_when_no_worktree_folder_is_visible(self) -> None:
        shutil.rmtree(self.p / ".claude/worktrees")
        before = self.branches()
        result = self.gc_run("--apply", "--prune-missing")
        self.assertEqual(result.returncode, 1)
        self.assertIn("can't see the paths", result.stderr)
        self.assertEqual(self.branches(), before)
        self.assertIn("worktrees/clean", run("git", "worktree", "list", cwd=self.p).stdout)

    def test_apply_keeps_worktrees_whose_folders_it_cant_see(self) -> None:
        # An unplugged drive looks the same as a deleted folder, and may hold uncommitted work.
        shutil.rmtree(self.p / ".claude/worktrees")
        result = self.gc_run("--apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue({"wt-clean", "wt-dirty"} <= self.branches())
        self.assertNotIn("merged", self.branches())
        listed = run("git", "worktree", "list", cwd=self.p).stdout
        self.assertIn("worktrees/clean", listed)
        self.assertIn("worktrees/dirty", listed)

    def test_report_keeps_a_worktree_whose_folder_is_gone(self) -> None:
        shutil.rmtree(self.p / ".claude/worktrees/clean")
        result = self.gc_run()
        self.assertEqual(self.lines(result.stdout)["wt-clean"], "keep MERGED")
        self.assertIn("worktree folder can't be seen", result.stdout)
        self.assertEqual(result.stdout.splitlines()[-2:], [
            "report only: re-run with --apply to remove the safe ones.",
            "1 kept because their worktree folder can't be seen. If the owner confirms those folders "
            "are gone or hold nothing to keep, run again with --apply --prune-missing."])

    def test_a_worktree_git_cannot_use_counts_as_unseen(self) -> None:
        # The folder is there but empty, like a mount point whose drive is unplugged.
        shutil.rmtree(self.p / ".claude/worktrees/clean")
        (self.p / ".claude/worktrees/clean").mkdir()
        result = self.gc_run("--apply")
        self.assertIn("worktree folder can't be seen", result.stdout)
        self.assertIn("wt-clean", self.branches())

    def test_a_worktree_whose_folder_is_gone_is_pruned_only_when_asked(self) -> None:
        shutil.rmtree(self.p / ".claude/worktrees/clean")
        self.gc_run("--apply")
        self.assertIn("worktrees/clean", run("git", "worktree", "list", cwd=self.p).stdout)
        self.assertIn("wt-clean", self.branches())
        self.gc_run("--apply", "--prune-missing")
        self.assertNotIn("worktrees/clean", run("git", "worktree", "list", cwd=self.p).stdout)
        self.assertNotIn("wt-clean", self.branches())
        self.assertIn("wt-dirty", self.branches())

    def test_a_worktree_moved_away_and_back_reports_its_changes(self) -> None:
        moved = self.repo.path.parent / "unplugged"
        shutil.move(str(self.p / ".claude/worktrees/dirty"), str(moved))
        self.gc_run("--apply")
        self.assertIn("wt-dirty", self.branches())
        shutil.move(str(moved), str(self.p / ".claude/worktrees/dirty"))
        result = self.gc_run()
        self.assertIn("uncommitted changes", result.stdout)
        self.assertTrue((self.p / ".claude/worktrees/dirty/scratch.txt").exists())

    def test_a_worktree_without_its_git_file_is_kept(self) -> None:
        (self.p / ".claude/worktrees/clean/.git").unlink()
        result = self.gc_run("--apply")
        self.assertIn("worktree folder can't be seen", result.stdout)
        self.assertIn("wt-clean", self.branches())

    def test_a_locked_worktree_whose_folder_is_gone_is_kept_even_when_pruning(self) -> None:
        g = lambda *a: run("git", *a, cwd=self.p)  # noqa: E731
        g("worktree", "lock", ".claude/worktrees/clean")
        g("worktree", "lock", ".claude/worktrees/dirty")
        shutil.rmtree(self.p / ".claude/worktrees")
        result = self.gc_run("--apply", "--prune-missing")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue({"wt-clean", "wt-dirty"} <= self.branches())
        listed = run("git", "worktree", "list", cwd=self.p).stdout
        self.assertIn("worktrees/clean", listed)
        self.assertIn("worktrees/dirty", listed)

    def test_a_worktree_git_status_fails_in_is_kept(self) -> None:
        index = self.p / ".git/worktrees/clean/index"
        index.write_bytes(b"not an index")
        result = self.gc_run("--apply")
        self.assertIn("git status failed", result.stdout)
        self.assertIn("wt-clean", self.branches())

    def test_prune_missing_needs_apply(self) -> None:
        shutil.rmtree(self.p / ".claude/worktrees/clean")
        result = self.gc_run("--prune-missing")
        self.assertEqual(result.returncode, 2)
        self.assertIn("only works with --apply", result.stderr)
        self.assertIn("worktrees/clean", run("git", "worktree", "list", cwd=self.p).stdout)


class BothLayoutsTests(unittest.TestCase):
    """Every script reads the new layout (.agent-workflow/) first and the old one (.claude/) second,
    so a repository works in either during the move (docs/plans/2026-12-10-agent-workflow.md, T4)."""

    def setUp(self) -> None:
        self.repo = Repo()
        self.repo.kit("init", "--level", "light")
        self.p = self.repo.path
        make_old_layout(self.p)
        run("git", "add", "-A", cwd=self.p)
        run("git", "commit", "-qm", "init", cwd=self.p)
        self.guard = self.p / ".claude/hooks/guard-default-branch.py"

    def tearDown(self) -> None:
        self.repo.close()

    def old_check(self) -> subprocess.CompletedProcess:
        return run(sys.executable, str(self.p / ".claude/workflow/check.py"), "--root", str(self.p))

    def move_config_and_lock(self) -> None:
        new = self.p / ".agent-workflow"
        new.mkdir(exist_ok=True)
        (self.p / ".claude/workflow.json").rename(new / "config.json")
        (self.p / ".claude/workflow.lock.json").rename(new / "lock.json")

    def config(self) -> Path:
        new = self.p / ".agent-workflow/config.json"
        return new if new.exists() else self.p / ".claude/workflow.json"

    def set_config(self, **values) -> None:
        cfg = self.config()
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), **values}))

    def edit(self, guard: Path, relative: str, workspace: bool = False) -> int:
        args = [sys.executable, str(guard)] + (["--workspace"] if workspace else [])
        payload = {"cwd": str(self.p), "tool_name": "Edit",
                   "tool_input": {"file_path": str(self.p / relative)}}
        return run(*args, stdin=json.dumps(payload)).returncode

    def test_the_guard_reads_exempt_folders_from_the_new_config(self) -> None:
        self.move_config_and_lock()
        self.set_config(branch_guard_exempt=["scratch"])
        self.assertEqual(self.edit(self.guard, "scratch/n.md"), 0)
        self.assertEqual(self.edit(self.guard, "src/a.py"), 2)

    def test_the_new_config_wins_when_both_exist(self) -> None:
        (self.p / ".agent-workflow").mkdir()
        shutil.copy(self.p / ".claude/workflow.json", self.p / ".agent-workflow/config.json")
        old = self.p / ".claude/workflow.json"
        old.write_text(json.dumps({**json.loads(old.read_text()), "branch_guard_exempt": ["scratch"]}))
        self.assertEqual(self.edit(self.guard, "scratch/n.md"), 2)

    def test_a_guard_at_the_new_path_finds_its_repository(self) -> None:
        moved = self.p / ".agent-workflow/hooks/guard-default-branch.py"
        moved.parent.mkdir(parents=True)
        shutil.copy(self.guard, moved)
        self.assertEqual(self.edit(moved, "src/a.py"), 2)
        run("git", "checkout", "-q", "-b", "feature", cwd=self.p)
        self.assertEqual(self.edit(moved, "src/a.py"), 0)

    def test_the_workspace_guard_recognises_either_lock_and_either_exclusion_key(self) -> None:
        kit_guard = PLUGIN / "kit/files/.agent-workflow/hooks/guard-default-branch.py"
        self.assertEqual(self.edit(kit_guard, "src/a.py", workspace=True), 2)
        self.move_config_and_lock()
        self.assertEqual(self.edit(kit_guard, "src/a.py", workspace=True), 2)
        for key in (".agent-workflow/hooks/guard-default-branch.py", ".claude/hooks/guard-default-branch.py"):
            lock_path = self.p / ".agent-workflow/lock.json"
            lock = json.loads(lock_path.read_text())
            lock["excluded"] = [key]
            lock_path.write_text(json.dumps(lock))
            self.assertEqual(self.edit(kit_guard, "src/a.py", workspace=True), 0, key)

    def test_the_check_reads_budgets_from_the_new_config(self) -> None:
        self.move_config_and_lock()
        self.assertEqual(self.old_check().returncode, 0)
        self.set_config(claude_md_max_bytes=10)
        out = self.old_check()
        self.assertEqual(out.returncode, 1)
        self.assertIn("over the 10 budget", out.stdout)

    def test_workflow_kit_reads_the_new_lock_and_config(self) -> None:
        self.move_config_and_lock()
        self.assertIn("current", self.repo.kit("status").stdout)
        self.assertFalse((self.p / ".claude/workflow.lock.json").exists())
        settings_path = self.p / ".claude/settings.json"
        settings = json.loads(settings_path.read_text())
        settings["permissions"]["deny"].remove("Read(**/.env)")
        settings_path.write_text(json.dumps(settings))
        self.set_config(permissions_deny_opt_out=["Read(**/.env)"])
        self.repo.kit("sync", "--apply")
        self.assertNotIn("Read(**/.env)", json.loads(settings_path.read_text())["permissions"]["deny"])
        self.assertFalse((self.p / ".claude/workflow.lock.json").exists())  # the lock stays where it is
        self.assertTrue((self.p / ".agent-workflow/lock.json").exists())
        self.assertEqual(self.repo.kit("check").returncode, 0)

    def test_the_stop_checks_read_the_new_config(self) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "stop_checks_layout", self.p / ".claude/hooks/stop-checks.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.CHECKOUT = str(self.p)
        self.assertIsNone(mod.load_checks())
        self.move_config_and_lock()
        self.set_config(stop_checks=[{"name": "t", "command": "true", "timeout_seconds": 5}])
        self.assertEqual([c["name"] for c in mod.load_checks()], ["t"])

    def both_configs(self, new: dict, old: dict) -> None:
        (self.p / ".agent-workflow").mkdir(exist_ok=True)
        base = json.loads((self.p / ".claude/workflow.json").read_text())
        (self.p / ".agent-workflow/config.json").write_text(json.dumps({**base, **new}))
        (self.p / ".claude/workflow.json").write_text(json.dumps({**base, **old}))

    def test_the_new_lock_wins_and_an_unrelated_exclusion_still_guards(self) -> None:
        kit_guard = PLUGIN / "kit/files/.agent-workflow/hooks/guard-default-branch.py"
        (self.p / ".agent-workflow").mkdir()
        lock = json.loads((self.p / ".claude/workflow.lock.json").read_text())
        (self.p / ".agent-workflow/lock.json").write_text(
            json.dumps({**lock, "excluded": [".claude/agents/reviewer.md"]}))
        self.assertEqual(self.edit(kit_guard, "src/a.py", workspace=True), 2)  # the control
        (self.p / ".agent-workflow/lock.json").write_text(
            json.dumps({**lock, "excluded": [".agent-workflow/hooks/guard-default-branch.py"]}))
        self.assertEqual(self.edit(kit_guard, "src/a.py", workspace=True), 0)  # the new lock wins

    def test_a_broken_new_file_never_hides_a_good_old_one(self) -> None:
        kit_guard = PLUGIN / "kit/files/.agent-workflow/hooks/guard-default-branch.py"
        (self.p / ".agent-workflow").mkdir()
        for broken in ("", "<<<<<<< HEAD\n{}\n=======\n", "[]"):
            (self.p / ".agent-workflow/lock.json").write_text(broken)
            self.assertEqual(self.edit(kit_guard, "src/a.py", workspace=True), 2, repr(broken))
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "stop_checks_broken", self.p / ".claude/hooks/stop-checks.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.CHECKOUT = str(self.p)
        self.set_config(stop_checks=[{"name": "old", "command": "true", "timeout_seconds": 5}])
        (self.p / ".agent-workflow/config.json").write_text("")
        self.assertEqual([c["name"] for c in mod.load_checks()], ["old"])

    def test_the_new_config_wins_for_the_check_the_opt_outs_and_the_stop_checks(self) -> None:
        self.both_configs({"claude_md_max_bytes": 10}, {})
        self.assertEqual(self.old_check().returncode, 1)
        self.both_configs({"permissions_deny_opt_out": ["Read(**/.env)"]}, {})
        settings_path = self.p / ".claude/settings.json"
        settings = json.loads(settings_path.read_text())
        settings["permissions"]["deny"].remove("Read(**/.env)")
        settings_path.write_text(json.dumps(settings))
        self.repo.kit("sync", "--apply")
        self.assertNotIn("Read(**/.env)", json.loads(settings_path.read_text())["permissions"]["deny"])
        import importlib.util
        spec = importlib.util.spec_from_file_location(  # the sync above moved the repository
            "stop_checks_both", self.p / ".agent-workflow/hooks/stop-checks.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.CHECKOUT = str(self.p)
        self.both_configs({"stop_checks": [{"name": "new", "command": "true"}]},
                          {"stop_checks": [{"name": "old", "command": "true"}]})
        self.assertEqual([c["name"] for c in mod.load_checks()], ["new"])

    def test_the_kit_runs_the_check_at_the_new_path_when_it_exists(self) -> None:
        (self.p / ".agent-workflow").mkdir()
        (self.p / ".agent-workflow/check.py").write_text("import sys\nprint('new check')\nsys.exit(3)\n")
        out = self.repo.kit("check")
        self.assertEqual(out.returncode, 3)
        self.assertIn("new check", out.stdout)

    def test_init_refuses_a_repository_in_the_old_layout_even_with_force(self) -> None:
        out = self.repo.kit("init", "--level", "light", "--force")
        self.assertEqual(out.returncode, 1)
        self.assertIn(".claude/workflow.lock.json", out.stdout)
        self.assertFalse((self.p / ".agent-workflow").exists())

    def test_sync_fails_while_the_installed_workspace_guard_is_out_of_date(self) -> None:
        home = Path(tempfile.mkdtemp())
        try:
            hooks, settings = home / "hooks", home / "settings.json"
            run(sys.executable, str(PLUGIN / "bin/workflow-kit"), "install-workspace-guard",
                "--settings", str(settings), "--hooks-dir", str(hooks))
            sync = lambda: self.repo.kit("sync", "--apply", "--hooks-dir", str(hooks))  # noqa: E731
            self.assertEqual(sync().returncode, 0)
            with open(hooks / "guard-kit-repos.py", "a") as f:
                f.write("\n# an older copy\n")
            out = sync()
            self.assertEqual(out.returncode, 1)
            self.assertIn("WORKSPACE", out.stdout)
            self.assertIn("install-workspace-guard", out.stdout)
            self.assertIn("from a merged kit commit", out.stdout)
            self.assertIn("Do not reinstall it yourself", out.stdout)
            self.assertEqual(self.repo.kit("sync", "--hooks-dir", str(hooks)).returncode, 0)  # dry run
            run(sys.executable, str(PLUGIN / "bin/workflow-kit"), "install-workspace-guard",
                "--settings", str(settings), "--hooks-dir", str(hooks))
            self.assertEqual(sync().returncode, 0)
            self.assertEqual(self.repo.kit("sync", "--apply", "--hooks-dir",
                                           str(home / "none")).returncode, 0)  # not installed
        finally:
            shutil.rmtree(home)

    def test_a_kit_outside_git_names_the_guard_by_its_hash(self) -> None:
        home = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(PLUGIN, home / "plugin")
            hooks = home / "hooks"
            hooks.mkdir()
            (hooks / "guard-kit-repos.py").write_text("# an older copy\n")
            out = run(sys.executable, str(home / "plugin/bin/workflow-kit"), "sync", "--apply",
                      "--target", str(self.p), "--hooks-dir", str(hooks))
            self.assertEqual(out.returncode, 1)
            self.assertIn("(guard sha256 ", out.stdout)
            self.assertNotIn("unknown", out.stdout)
        finally:
            shutil.rmtree(home)

    def test_a_broken_new_lock_stops_sync_with_a_clear_message(self) -> None:
        self.move_config_and_lock()
        (self.p / ".agent-workflow/lock.json").write_text("")
        for command in ("sync", "status"):
            out = self.repo.kit(command)
            self.assertEqual(out.returncode, 1)
            self.assertIn("lock.json could not be read as JSON", out.stderr)
            self.assertNotIn("Traceback", out.stderr)
        (self.p / ".agent-workflow/lock.json").write_text("[]")
        self.assertIn("is not a JSON object", self.repo.kit("status").stderr)


class MoveTests(unittest.TestCase):
    """The first `sync --apply` moves a repository from the old layout (.claude/) to .agent-workflow/
    (docs/plans/2026-12-10-agent-workflow.md, T5)."""

    STUBS = (".claude/hooks/guard-default-branch.py", ".claude/hooks/stop-checks.py",
             ".claude/workflow/check.py")

    def setUp(self) -> None:
        self.repo = Repo()
        self.repo.kit("init", "--level", "light")
        self.p = self.repo.path
        make_old_layout(self.p)
        self.commit("old layout")

    def tearDown(self) -> None:
        self.repo.close()

    def commit(self, message: str) -> None:
        run("git", "add", "-A", cwd=self.p)
        run("git", "commit", "-qm", message, cwd=self.p)

    def settings(self) -> dict:
        return json.loads((self.p / ".claude/settings.json").read_text())

    def commands(self) -> list:
        hooks = self.settings().get("hooks", {})
        return [h["command"] for groups in hooks.values() for g in groups for h in g.get("hooks", [])]

    def lock(self) -> dict:
        return json.loads((self.p / ".agent-workflow/lock.json").read_text())

    def guard_on_main(self, script: Path) -> int:
        payload = {"cwd": str(self.p), "tool_name": "Edit",
                   "tool_input": {"file_path": str(self.p / "README.md")}}
        return run(sys.executable, str(script), stdin=json.dumps(payload)).returncode

    def test_a_clean_repository_moves_and_a_second_sync_changes_nothing(self) -> None:
        out = self.repo.kit("sync", "--apply")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        p = self.p
        self.assertFalse((p / ".claude/workflow.lock.json").exists())
        self.assertFalse((p / ".claude/workflow.json").exists())
        self.assertTrue((p / ".agent-workflow/config.json").exists())
        for old, new in OLD_TO_NEW.items():
            self.assertEqual((p / new).read_bytes(), (PLUGIN / "kit/files" / new).read_bytes(), new)
            if old in self.STUBS:
                self.assertIn(b"Moved:", (p / old).read_bytes(), old)
            else:
                self.assertFalse((p / old).exists(), old)
        lock = self.lock()
        self.assertTrue(lock["legacy"])
        self.assertFalse(any(k in lock["files"] for k in (".claude/workflow/gc.py", ".claude/review-checklists.md")))
        self.assertTrue(all(stub in lock["files"] for stub in self.STUBS))
        commands = self.commands()
        self.assertEqual(len(commands), 3)
        self.assertTrue(all(".agent-workflow/hooks/" in c for c in commands), commands)
        self.assertIn("Edit(**/.agent-workflow/**)", self.settings()["permissions"]["ask"])
        self.assertEqual(self.repo.check().returncode, 0)
        self.commit("moved")
        again = self.repo.kit("sync", "--apply")
        self.assertEqual(again.returncode, 0, again.stdout)
        self.assertEqual(run("git", "status", "--porcelain", cwd=p).stdout, "")

    def test_a_dry_run_shows_the_move_and_writes_nothing(self) -> None:
        out = self.repo.kit("sync")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn("would move .claude/workflow/gc.py -> .agent-workflow/gc.py", out.stdout)
        self.assertIn("would move .claude/workflow.json -> .agent-workflow/config.json", out.stdout)
        self.assertNotIn("REVIEW", out.stdout)
        self.assertEqual(run("git", "status", "--porcelain", cwd=self.p).stdout, "")
        status = self.repo.kit("status")
        self.assertIn("layout    old", status.stdout)
        self.assertNotIn("untracked", status.stdout)

    def test_edits_exclusions_and_opt_outs_survive_the_move(self) -> None:
        p = self.p
        guard = p / ".claude/hooks/guard-default-branch.py"
        guard.write_text(guard.read_text() + "# a local tweak\n")
        self.repo.kit("exclude", ".claude/hooks/stop-checks.py")
        (p / ".claude/hooks/stop-checks.py").unlink()
        settings = self.settings()
        settings["hooks"]["PreToolUse"] = [g for g in settings["hooks"]["PreToolUse"]
                                          if "stop-checks.py" not in json.dumps(g)]
        del settings["hooks"]["Stop"]
        settings["permissions"]["deny"].remove("Bash(sudo *)")
        (p / ".claude/settings.json").write_text(json.dumps(settings, indent=2))
        cfg = json.loads((p / ".claude/workflow.json").read_text())
        (p / ".claude/workflow.json").write_text(json.dumps({**cfg, "permissions_deny_opt_out": ["Bash(sudo *)"]}))
        (p / ".github/workflows").mkdir(parents=True)
        (p / ".github/workflows/ci.yml").write_text("steps:\n  - run: python3 .claude/workflow/check.py\n")
        (p / "docs/plans").mkdir(parents=True, exist_ok=True)
        (p / "docs/plans/2026-01-01-history.md").write_text(
            "# History\n\n- **Status:** Done\n\nRan `.claude/workflow/check.py`.\n")
        with open(p / "CLAUDE.md", "a") as f:
            f.write("\nThe guard lives in `.claude/hooks/guard-default-branch.py`.\n")
        self.commit("the repository's own changes")

        out = self.repo.kit("sync", "--apply")
        self.assertEqual(out.returncode, 1, out.stdout)
        # The edited guard is kept, reported and not wired; the kit's copy is at the new path.
        self.assertIn("# a local tweak", guard.read_text())
        self.assertIn("REVIEW    .claude/hooks/guard-default-branch.py (changed in both)", out.stdout)
        self.assertTrue((p / ".agent-workflow/hooks/guard-default-branch.py").exists())
        self.assertFalse(any(".claude/hooks/" in c for c in self.commands()), self.commands())
        # The excluded Stop checks stay excluded at both paths and unwired, with no stub.
        lock = self.lock()
        for path in (".claude/hooks/stop-checks.py", ".agent-workflow/hooks/stop-checks.py"):
            self.assertIn(path, lock["excluded"])
            self.assertFalse((p / path).exists(), path)
        self.assertFalse(any("stop-checks.py" in c for c in self.commands()))
        # The opted-out rule stays out.
        self.assertNotIn("Bash(sudo *)", self.settings()["permissions"]["deny"])
        # The lines that still name an old path are listed.
        self.assertIn("OLD PATH  .github/workflows/ci.yml:2:", out.stdout)
        self.assertIn("OLD PATH  CLAUDE.md:", out.stdout)
        self.assertNotIn("OLD PATH  .claude/hooks/guard-default-branch.py", out.stdout)
        self.assertNotIn("OLD PATH  docs/plans/2026-01-01-history.md", out.stdout)  # a record

        # The owner merges the edit into the new copy and deletes the old one.
        (p / ".agent-workflow/hooks/guard-default-branch.py").write_text(guard.read_text())
        guard.unlink()
        self.assertEqual(self.repo.kit("resolve", ".agent-workflow/hooks/guard-default-branch.py").returncode, 0)
        after = self.repo.kit("sync", "--apply")
        self.assertEqual(after.returncode, 0, after.stdout)
        self.assertIn(b"Moved:", guard.read_bytes())  # the stub arrives once the old copy is gone
        self.assertNotIn("moved", self.lock())

    def test_a_hand_written_hook_command_gets_a_review_and_a_non_zero_exit(self) -> None:
        settings = self.settings()
        custom = "python3 .claude/hooks/guard-default-branch.py"
        for g in settings["hooks"]["PreToolUse"]:
            for h in g["hooks"]:
                if "guard-default-branch.py" in h["command"]:
                    h["command"] = custom
        (self.p / ".claude/settings.json").write_text(json.dumps(settings, indent=2))
        out = self.repo.kit("sync", "--apply")
        self.assertEqual(out.returncode, 1)
        self.assertIn("REVIEW    .claude/settings.json: the branch guard's hook command was changed here",
                      out.stdout)
        self.assertIn(custom, self.commands())
        # Its old path now holds the stub, so the guard it runs still blocks an edit on main.
        self.assertEqual(self.guard_on_main(self.p / ".claude/hooks/guard-default-branch.py"), 2)

    def test_the_stubs_pass_on_arguments_input_and_exit_code(self) -> None:
        self.repo.kit("sync", "--apply")
        stub_check = [sys.executable, str(self.p / ".claude/workflow/check.py"), "--root", str(self.p)]
        self.assertEqual(run(*stub_check).returncode, 0)
        cfg = self.p / ".agent-workflow/config.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "claude_md_max_bytes": 10}))
        failing = run(*stub_check)
        self.assertEqual(failing.returncode, 1)
        self.assertIn("CLAUDE.md", failing.stdout)
        self.assertEqual(self.guard_on_main(self.p / ".claude/hooks/guard-default-branch.py"), 2)
        run("git", "switch", "-qc", "feature", cwd=self.p)
        self.assertEqual(self.guard_on_main(self.p / ".claude/hooks/guard-default-branch.py"), 0)
        stop = run(sys.executable, str(self.p / ".claude/hooks/stop-checks.py"), "stop",
                   stdin=json.dumps({"session_id": "s"}))
        self.assertEqual(stop.returncode, 0, stop.stderr)
        (self.p / ".agent-workflow/check.py").unlink()
        self.assertNotEqual(run(*stub_check).returncode, 0)  # a missing checker never passes

    def test_an_edited_script_that_cannot_read_the_new_config_blocks_the_move(self) -> None:
        for script in (".claude/workflow/check.py", ".claude/hooks/stop-checks.py",
                       ".claude/hooks/guard-default-branch.py"):
            with self.subTest(script=script):
                original = (self.p / script).read_bytes()
                (self.p / script).write_text("import json\njson.load(open('.claude/workflow.json'))\n")
                for args in (("sync",), ("sync", "--apply")):
                    out = self.repo.kit(*args)
                    self.assertEqual(out.returncode, 1, out.stdout)
                    self.assertIn(f"REVIEW    {script} is edited here", out.stdout)
                    self.assertIn("Nothing was moved", out.stdout)
                self.assertTrue((self.p / ".claude/workflow.lock.json").exists())
                self.assertFalse((self.p / ".agent-workflow").exists())
                (self.p / script).write_bytes(original)

    def test_an_edited_script_that_reads_the_new_config_moves(self) -> None:
        check = self.p / ".claude/workflow/check.py"
        check.write_text(check.read_text() + "# a local tweak\n")
        out = self.repo.kit("sync", "--apply")
        self.assertIn("kept      .claude/workflow/check.py (edited here)", out.stdout)
        self.assertTrue((self.p / ".agent-workflow/lock.json").exists())

    def test_a_repository_made_by_this_kit_gets_no_stubs(self) -> None:
        fresh = Repo()
        try:
            fresh.kit("init", "--level", "light")
            fresh.kit("sync", "--apply")
            self.assertNotIn("legacy", json.loads((fresh.path / ".agent-workflow/lock.json").read_text()))
            for stub in self.STUBS:
                self.assertFalse((fresh.path / stub).exists(), stub)
        finally:
            fresh.close()

    def test_when_both_configs_exist_the_new_one_is_kept(self) -> None:
        (self.p / ".agent-workflow").mkdir()
        (self.p / ".agent-workflow/config.json").write_text('{"claude_md_max_bytes": 99999}')
        out = self.repo.kit("sync", "--apply")
        self.assertIn("both exist", out.stdout)
        self.assertEqual(json.loads((self.p / ".agent-workflow/config.json").read_text()),
                         {"claude_md_max_bytes": 99999})
        self.assertTrue((self.p / ".claude/workflow.json").exists())

    def test_resolve_waits_for_the_move(self) -> None:
        out = self.repo.kit("resolve", ".agent-workflow/check.py")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("old layout", out.stderr)

    def test_the_stubs_go_together_once_nothing_names_an_old_path(self) -> None:
        self.repo.kit("sync", "--apply")
        # One by one they can't be excluded: the workspace guard would read that as an opt-out.
        refused = self.repo.kit("exclude", ".claude/hooks/guard-default-branch.py")
        self.assertNotEqual(refused.returncode, 0)
        self.assertNotIn(".claude/hooks/guard-default-branch.py", self.lock()["excluded"])
        with open(self.p / "CLAUDE.md", "a") as f:
            f.write("\nRun `python3 .claude/workflow/check.py`.\n")
        self.assertEqual(self.repo.check().returncode, 0)  # the stubs still answer there
        blocked = self.repo.kit("drop-stubs")
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("OLD PATH  CLAUDE.md:", blocked.stdout)
        self.assertTrue(all((self.p / stub).exists() for stub in self.STUBS))
        text = (self.p / "CLAUDE.md").read_text()
        (self.p / "CLAUDE.md").write_text(text.replace(".claude/workflow/check.py", ".agent-workflow/check.py"))
        out = self.repo.kit("drop-stubs")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertFalse(any((self.p / stub).exists() for stub in self.STUBS))
        self.assertNotIn("legacy", self.lock())
        again = self.repo.kit("sync", "--apply")
        self.assertEqual(again.returncode, 0, again.stdout)
        self.assertFalse(any((self.p / stub).exists() for stub in self.STUBS))
        self.assertEqual(len(self.commands()), 3)  # dropping the stubs unwires nothing
        # From now on the check fails on an old path, which no stub answers any more.
        (self.p / "CLAUDE.md").write_text(text)
        out = self.repo.check()
        self.assertEqual(out.returncode, 1)
        self.assertIn("old paths: CLAUDE.md:", out.stdout)

    def test_a_dry_run_lists_a_hand_changed_hook_command_as_the_apply_will(self) -> None:
        settings = self.settings()
        for g in settings["hooks"]["PreToolUse"]:
            for h in g["hooks"]:
                if "guard-default-branch.py" in h["command"]:
                    h["command"] += " --verbose"
        (self.p / ".claude/settings.json").write_text(json.dumps(settings, indent=2))
        self.commit("a hand-changed guard command")
        self.assertIn("OLD PATH  .claude/settings.json:", self.repo.kit("sync").stdout)
        self.assertIn("OLD PATH  .claude/settings.json:", self.repo.kit("sync", "--apply").stdout)

    def test_an_open_plan_is_listed_and_a_closed_one_is_not(self) -> None:
        plans = self.p / "docs/plans"
        plans.mkdir(parents=True, exist_ok=True)
        (plans / "2026-01-01-open.md").write_text("# Open\n\n- **Status:** Approved\n\nRun `.claude/workflow/check.py`.\n")
        (plans / "2026-01-02-done.md").write_text("# Done\n\n- **Status:** Done\n\nRan `.claude/workflow/check.py`.\n")
        (plans / "2026-01-02-done-log.md").write_text("Ran `.claude/workflow/check.py`.\n")
        self.commit("plans")
        out = self.repo.kit("sync", "--apply").stdout
        self.assertIn("OLD PATH  docs/plans/2026-01-01-open.md:", out)
        self.assertNotIn("2026-01-02-done", out)

    def test_drop_stubs_works_with_the_lock_committed(self) -> None:
        self.repo.kit("sync", "--apply")
        text = (self.p / "CLAUDE.md").read_text()
        for old, new in OLD_TO_NEW.items():
            text = text.replace(old, new)
        (self.p / "CLAUDE.md").write_text(text)
        self.commit("moved, with the lock committed")
        again = self.repo.kit("sync", "--apply")
        self.assertNotIn("OLD PATH  .agent-workflow/lock.json", again.stdout)
        out = self.repo.kit("drop-stubs")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertFalse(any((self.p / stub).exists() for stub in self.STUBS))

    def test_a_move_cut_short_finishes_on_the_next_sync(self) -> None:
        # Simulate a sync that wrote the new files and the stubs, then stopped before the lock.
        for old, new in OLD_TO_NEW.items():
            (self.p / new).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(PLUGIN / "kit/files" / new, self.p / new)
        for stub in self.STUBS:
            name = Path(stub).name
            shutil.copy(PLUGIN / "kit/files/legacy" / name, self.p / stub)
        out = self.repo.kit("sync", "--apply")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertNotIn("edited here", out.stdout)
        self.assertNotIn("moved", self.lock())
        self.assertTrue(all(stub in self.lock()["files"] for stub in self.STUBS))

    def test_a_dry_run_moving_up_a_level_does_not_seed_the_config_it_moves(self) -> None:
        out = self.repo.kit("sync", "--level", "full")
        self.assertIn("would move .claude/workflow.json -> .agent-workflow/config.json", out.stdout)
        self.assertNotIn("would seed .agent-workflow/config.json", out.stdout)
        self.assertNotIn("OLD PATH  .claude/settings.json", out.stdout)
        applied = self.repo.kit("sync", "--apply", "--level", "full")
        self.assertNotIn("seeded    .agent-workflow/config.json", applied.stdout)

    def test_drop_stubs_refuses_when_git_cannot_list_the_lines(self) -> None:
        self.repo.kit("sync", "--apply")
        shutil.move(str(self.p / ".git"), str(self.p / ".git-away"))
        try:
            out = self.repo.kit("drop-stubs")
            self.assertEqual(out.returncode, 1)
            self.assertTrue(all((self.p / stub).exists() for stub in self.STUBS))
        finally:
            shutil.move(str(self.p / ".git-away"), str(self.p / ".git"))

    def test_an_edit_with_bytes_that_are_not_utf8_is_reported_not_a_crash(self) -> None:
        checklists = self.p / ".claude/review-checklists.md"
        checklists.write_bytes(checklists.read_bytes() + b"\xff\n")
        out = self.repo.kit("sync", "--apply")
        self.assertNotIn("Traceback", out.stderr)
        self.assertIn("REVIEW    .claude/review-checklists.md (changed in both)", out.stdout)


class ToolsTests(unittest.TestCase):
    """The lock names the repository's tools (docs/plans/2026-12-10-agent-workflow.md, T6)."""

    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path

    def tearDown(self) -> None:
        self.repo.close()

    def lock(self) -> dict:
        return json.loads((self.p / ".agent-workflow/lock.json").read_text())

    def commit(self) -> None:
        run("git", "add", "-A", cwd=self.p)
        run("git", "commit", "-qm", "c", cwd=self.p)

    def test_init_records_claude_by_default(self) -> None:
        self.repo.kit("init", "--level", "light")
        self.assertEqual(self.lock()["tools"], ["claude"])
        self.assertIn("tools claude;", self.repo.kit("status").stdout)

    def test_a_lock_without_tools_syncs_to_the_same_files(self) -> None:
        self.repo.kit("init", "--level", "full")
        lock = self.lock()
        del lock["tools"]
        (self.p / ".agent-workflow/lock.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
        self.commit()
        out = self.repo.kit("sync", "--apply")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertEqual(run("git", "status", "--porcelain", cwd=self.p).stdout, "")
        self.assertIn("tools claude;", self.repo.kit("status").stdout)

    def test_init_for_antigravity_alone_writes_nothing_for_claude_code(self) -> None:
        out = self.repo.kit("init", "--level", "full", "--tools", "antigravity")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertFalse((self.p / ".claude").exists())
        self.assertFalse((self.p / "CLAUDE.md").exists())
        self.assertEqual(self.lock()["tools"], ["antigravity"])
        self.assertTrue((self.p / ".agent-workflow/hooks/guard-default-branch.py").exists())

    def test_unknown_tools_are_refused(self) -> None:
        out = self.repo.kit("init", "--level", "light", "--tools", "claude,codex")
        self.assertNotEqual(out.returncode, 0)
        self.assertFalse((self.p / ".agent-workflow").exists())

    def test_adding_a_tool_keeps_the_claude_md_and_says_how_to_split_it(self) -> None:
        self.repo.kit("init", "--level", "light")
        before = (self.p / "CLAUDE.md").read_bytes()
        self.commit()
        out = self.repo.kit("sync", "--apply", "--add-tool", "antigravity")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertEqual(self.lock()["tools"], ["claude", "antigravity"])
        self.assertEqual((self.p / "CLAUDE.md").read_bytes(), before)
        self.assertIn("split-instructions", out.stdout)
        changed = run("git", "status", "--porcelain", cwd=self.p).stdout.split("\n")
        self.assertFalse([line for line in changed if line and "lock.json" not in line
                          and ".agents/" not in line and "AGENTS.md" not in line], changed)

    def test_a_renderer_the_kit_does_not_know_stops_the_command(self) -> None:
        own = Repo(own_kit=True)
        try:
            manifest_path = own.plugin / "kit/manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["files"].append({"target": "x.md", "render": "nothing-by-this-name",
                                      "mode": "managed", "levels": ["light"]})
            manifest_path.write_text(json.dumps(manifest))
            out = own.kit("init", "--level", "light")
            self.assertNotEqual(out.returncode, 0)
            self.assertIn("unknown renderer", out.stderr)
        finally:
            own.close()


class InstructionsTests(unittest.TestCase):
    """One instructions file for every tool, and Antigravity's rules and skills
    (docs/plans/2026-12-10-agent-workflow.md, T7)."""

    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path

    def tearDown(self) -> None:
        self.repo.close()

    def init(self, level: str, tools: str) -> None:
        out = self.repo.kit("init", "--level", level, "--tools", tools)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def assert_check(self, code: int, needle: str = "") -> subprocess.CompletedProcess:
        out = self.repo.check()
        self.assertEqual(out.returncode, code, out.stdout)
        self.assertIn(needle, out.stdout)
        return out

    def test_a_clean_repository_passes_for_each_set_of_tools(self) -> None:
        for level in ("light", "full"):
            for tools in ("claude", "antigravity", "claude,antigravity"):
                with self.subTest(level=level, tools=tools):
                    self.repo.close()
                    self.repo = Repo()
                    self.p = self.repo.path
                    self.init(level, tools)
                    self.assert_check(0)
                    self.assertEqual((self.p / "AGENTS.md").exists(), "antigravity" in tools)
                    self.assertEqual((self.p / "CLAUDE.md").exists(), "claude" in tools)
                    self.assertEqual((self.p / ".agents").exists(), "antigravity" in tools)
                    self.assertEqual((self.p / ".claude").exists(), "claude" in tools)

    def test_with_both_tools_claude_md_imports_agents_md(self) -> None:
        self.init("full", "claude,antigravity")
        self.assertTrue((self.p / "CLAUDE.md").read_text().startswith("@AGENTS.md\n"))
        rule = (self.p / ".agents/rules/unattended-agent-prs.md").read_text()
        self.assertTrue(rule.startswith("---\ntrigger: always_on\n---\n"))
        self.assertEqual(rule.split("---\n", 2)[2].lstrip("\n"),
                         (self.p / ".claude/rules/unattended-agent-prs.md").read_text())
        self.assertIn("@[decisions index](../../docs/decisions.md)",
                      (self.p / ".agents/rules/workflow-decisions.md").read_text())
        for skill in ("checkpoint", "handoff", "gc", "parallel-work"):
            self.assertEqual((self.p / f".agents/skills/{skill}/SKILL.md").read_bytes(),
                             (self.p / f".claude/skills/{skill}/SKILL.md").read_bytes())

    def test_split_instructions_moves_the_text_and_lists_claude_lines(self) -> None:
        self.init("full", "claude")
        original = (self.p / "CLAUDE.md").read_text()
        out = self.repo.kit("sync", "--apply", "--add-tool", "antigravity")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assert_check(1, "first line must be `@AGENTS.md`")
        dry = self.repo.kit("split-instructions")
        self.assertIn("would move CLAUDE.md -> AGENTS.md", dry.stdout)
        self.assertFalse((self.p / "AGENTS.md").exists())
        out = self.repo.kit("split-instructions", "--apply")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertEqual((self.p / "AGENTS.md").read_text(), original)
        self.assertTrue((self.p / "CLAUDE.md").read_text().startswith("@AGENTS.md\n"))
        self.assertIn("AGENTS.md:", out.stdout)
        self.assertIn("Opus", out.stdout)
        self.assert_check(0)

    def test_split_instructions_refuses_when_agents_md_exists(self) -> None:
        self.init("light", "claude")
        (self.p / "AGENTS.md").write_text("# Someone else's\n")
        before = (self.p / "CLAUDE.md").read_bytes()
        out = self.repo.kit("split-instructions", "--apply")
        self.assertEqual(out.returncode, 1)
        self.assertEqual((self.p / "CLAUDE.md").read_bytes(), before)
        self.assertEqual((self.p / "AGENTS.md").read_text(), "# Someone else's\n")

    def test_a_claude_only_repository_ignores_an_unrelated_agents_md(self) -> None:
        self.init("light", "claude")
        (self.p / "AGENTS.md").write_text("# For another tool\n" + "x" * 30000 + "\n")
        self.assert_check(0)

    def test_a_claude_only_repository_ignores_another_tools_agents_folder(self) -> None:
        self.init("light", "claude")
        (self.p / ".agents/skills/deploy").mkdir(parents=True)
        (self.p / ".agents/skills/deploy/SKILL.md").write_text("no header\n")
        (self.p / ".agents/rules").mkdir(parents=True)
        (self.p / ".agents/rules/style.md").write_text("# No header\n")
        self.assert_check(0)

    def test_adding_a_tool_beside_an_existing_agents_md_says_to_merge_by_hand(self) -> None:
        self.init("light", "claude")
        (self.p / "AGENTS.md").write_text("# Already here\n")
        out = self.repo.kit("sync", "--apply", "--add-tool", "antigravity")
        self.assertIn("merge CLAUDE.md's text into AGENTS.md by hand", out.stdout)
        self.assertIn("Until then check.py fails", out.stdout)
        self.assertEqual((self.p / "AGENTS.md").read_text(), "# Already here\n")

    def test_drifted_skill_copies_fail(self) -> None:
        self.init("light", "claude,antigravity")
        with open(self.p / ".agents/skills/handoff/SKILL.md", "a") as f:
            f.write("\nA local change in one copy only.\n")
        self.assert_check(1, "handoff: the copies in .claude/skills/ and .agents/skills/ differ")

    def test_a_file_over_antigravitys_cut_after_its_includes_fails(self) -> None:
        self.init("light", "antigravity")
        (self.p / "docs/big.md").write_text("x" * 25000 + "\n")
        with open(self.p / "AGENTS.md", "a") as f:
            f.write("\n@[big](docs/big.md)\n")
        self.assert_check(1, "AGENTS.md: ")
        (self.p / "docs/big.md").write_text("small\n")
        self.assert_check(0)
        (self.p / "docs/decisions.md").write_text("x" * 25000 + "\n")
        self.assert_check(1, ".agents/rules/workflow-decisions.md: ")  # it includes the index

    def test_an_include_of_a_missing_file_fails(self) -> None:
        self.init("light", "antigravity")
        with open(self.p / "AGENTS.md", "a") as f:
            f.write("\n@[gone](docs/gone.md)\n")
        self.assert_check(1, "includes `docs/gone.md`, which does not exist")

    def test_an_antigravity_rule_needs_a_known_trigger(self) -> None:
        self.init("light", "antigravity")
        (self.p / ".agents/rules/mine.md").write_text("# No header\n")
        self.assert_check(1, ".agents/rules/mine.md: needs a header with `trigger:`")
        (self.p / ".agents/rules/mine.md").write_text("---\ntrigger: model_decision\n---\n# Mine\n")
        self.assert_check(0)

    def test_with_both_tools_the_two_files_share_one_budget(self) -> None:
        self.init("light", "claude,antigravity")
        cfg = self.p / ".agent-workflow/config.json"
        size = (self.p / "CLAUDE.md").stat().st_size + (self.p / "AGENTS.md").stat().st_size
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "claude_md_max_bytes": size - 1}))
        self.assert_check(1, "with AGENTS.md")


class KitConsistencyTests(unittest.TestCase):
    def test_manifest_lists_every_kit_file_and_nothing_else(self) -> None:
        kit = PLUGIN / "kit"
        entries = json.loads((kit / "manifest.json").read_text())["files"]
        listed = {("seeds" if e["mode"] == "seeded" else "files") + "/" + e["source"] for e in entries
                  if "source" in e}  # a rendered entry has no file of its own
        listed |= {f"roles/{e['role']}.md" for e in entries if "role" in e}
        on_disk = {str(p.relative_to(kit)) for p in kit.rglob("*")
                   if p.is_file() and p.name != "manifest.json" and "__pycache__" not in p.parts}
        self.assertEqual(listed, on_disk)

    def test_every_agent_and_skill_a_skeleton_names_is_installed_at_its_level(self) -> None:
        import re
        entries = json.loads((PLUGIN / "kit/manifest.json").read_text())["files"]
        for level in ("light", "full"):
            text = (PLUGIN / f"kit/seeds/CLAUDE.{level}.md").read_text()
            installed = {Path(e["target"]).stem if "/agents/" in e["target"] else Path(e["target"]).parent.name
                         for e in entries if level in e["levels"]
                         and ("/agents/" in e["target"] or "/skills/" in e["target"])}
            known = {"Explore" if n == "explore" else n for n in installed}
            all_names = {"planner", "architect", "executor", "reviewer", "Explore",
                         "checkpoint", "handoff", "parallel-work"}
            for name in all_names:
                if f"`{name}`" in text:
                    self.assertIn(name, known, f"CLAUDE.{level}.md names `{name}`")

    def test_a_kit_file_named_in_another_is_installed_at_its_levels(self) -> None:
        import re
        entries = json.loads((PLUGIN / "kit/manifest.json").read_text())["files"]
        levels_of = {e["target"]: set(e["levels"]) for e in entries if e["mode"] == "managed"}
        for e in entries:
            if "source" not in e:
                continue  # rendered: its sources are checked through the renderer's tests
            folder = "seeds" if e["mode"] == "seeded" else "files"
            text = (PLUGIN / "kit" / folder / e["source"]).read_text()
            for ref in set(re.findall(r"`(\.(?:claude|agent-workflow)/[\w./-]+)`", text)) & levels_of.keys():
                missing = set(e["levels"]) - levels_of[ref]
                self.assertFalse(missing, f"{e['source']} points to {ref}, which is not installed at {missing}")

    def test_the_unattended_agent_rule_loads_in_every_session_at_both_levels(self) -> None:
        entries = json.loads((PLUGIN / "kit/manifest.json").read_text())["files"]
        target = ".claude/rules/unattended-agent-prs.md"
        entry = next(e for e in entries if e["target"] == target)
        self.assertEqual((entry["mode"], set(entry["levels"])), ("managed", {"light", "full"}))
        # A `paths:` header would load it only beside matching files, so it must have none.
        text = (PLUGIN / "kit/files" / entry["source"]).read_text()
        self.assertFalse(text.startswith("---"), f"{target} must not have a header")

    def test_every_skill_installed_at_a_level_is_named_by_its_skeleton(self) -> None:
        entries = json.loads((PLUGIN / "kit/manifest.json").read_text())["files"]
        for level, name in (("light", "CLAUDE"), ("full", "CLAUDE"), ("light", "AGENTS"), ("full", "AGENTS")):
            text = (PLUGIN / f"kit/seeds/{name}.{level}.md").read_text()
            for e in entries:
                if level in e["levels"] and "/skills/" in e["target"]:
                    name = Path(e["target"]).parent.name
                    self.assertIn(f"`{name}`", text, f"CLAUDE.{level}.md must name `{name}`")


class TrustCheckoutAndPlantBreakTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()
        self.p = self.repo.path
        self.repo.kit("init", "--level", "light", "--tools", "claude,antigravity")
        (self.p / ".gitignore").write_text("__pycache__/\n")
        (self.p / "src").mkdir()
        (self.p / "src/calc.py").write_text("def add(a, b):\n    return a + b\n")
        (self.p / "tests").mkdir()
        (self.p / "tests/test_calc.py").write_text(
            "import unittest\nfrom src.calc import add\n"
            "class T(unittest.TestCase):\n"
            "    def test_add(self):\n"
            "        self.assertEqual(add(2, 3), 5)\n"
        )
        run("git", "add", "-A", cwd=self.p)
        run("git", "commit", "-qm", "init", cwd=self.p)
        # Add a bare remote so origin/main exists as in real repositories.
        self.remote = self.repo.tmp / "origin.git"
        run("git", "init", "--bare", "-q", str(self.remote))
        run("git", "remote", "add", "origin", str(self.remote), cwd=self.p)
        run("git", "push", "-q", "-u", "origin", "main", cwd=self.p)

    def tearDown(self) -> None:
        self.repo.close()

    def trust(self, root: Path | None = None, *extra: str) -> subprocess.CompletedProcess:
        return run(sys.executable, str(self.p / ".agent-workflow/check.py"),
                   "--trust-checkout", "--root", str(root or self.p), *extra)

    def test_trust_checkout_accepts_feature_branch_and_rejects_unattended_branches(self) -> None:
        run("git", "checkout", "-qb", "feature/clean", cwd=self.p)
        (self.p / "src/calc.py").write_text("def add(a, b):\n    return a + b\n# ok\n")
        run("git", "commit", "-qam", "clean", cwd=self.p)
        ok = self.trust()
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("trusted:", ok.stdout)

        # Current branch starting with agent/ or copilot/ fails.
        for prefix in ("agent/task-1", "copilot/fix-2"):
            run("git", "checkout", "-qb", prefix, "main", cwd=self.p)
            bad = self.trust()
            self.assertEqual(bad.returncode, 1)
            self.assertIn("UNTRUSTED:", bad.stdout)

        # A feature branch that contains commits from an agent/ branch also fails.
        (self.p / "src/calc.py").write_text("def add(a, b):\n    return a + b + 0\n")
        run("git", "commit", "-qam", "unattended work", cwd=self.p)
        run("git", "checkout", "-qb", "my-wrapper", cwd=self.p)
        bad_merge = self.trust()
        self.assertEqual(bad_merge.returncode, 1)
        self.assertIn("UNTRUSTED:", bad_merge.stdout)
        self.assertIn("copilot/fix-2", bad_merge.stdout)

    def test_trust_checkout_rejects_local_only_repo_with_agent_branch(self) -> None:
        run("git", "remote", "remove", "origin", cwd=self.p)
        run("git", "branch", "agent/old", cwd=self.p)
        bad = self.trust()
        self.assertEqual(bad.returncode, 1)
        self.assertIn("UNTRUSTED:", bad.stdout)

    def test_plant_break_enforces_worktree_catches_breaks_and_restores_cleanly(self) -> None:
        plant = self.p / ".agent-workflow/plant-break.py"
        # Refuses main checkout (not a linked worktree).
        r_main = run(sys.executable, str(plant), "--repo", str(self.p), "--file", "src/calc.py",
                     "--find", "a + b", "--replace", "a - b", "--", sys.executable, "-m", "unittest")
        self.assertEqual(r_main.returncode, 2)
        self.assertIn("never the main checkout", r_main.stderr)

        # Create a disposable detached worktree of a feature branch commit.
        run("git", "checkout", "-qb", "feat", cwd=self.p)
        wt = self.repo.tmp / "disposable-wt"
        run("git", "worktree", "add", "--detach", "-q", str(wt), "HEAD", cwd=self.p)

        # Refuses test files.
        r_test = run(sys.executable, str(plant), "--repo", str(wt), "--file", "tests/test_calc.py",
                     "--find", "5", "--replace", "6", "--", sys.executable, "-m", "unittest")
        self.assertEqual(r_test.returncode, 2)
        self.assertIn("never plant breaks in test", r_test.stderr)

        # Catches a planted break and restores file cleanly.
        r_caught = run(sys.executable, str(plant), "--repo", str(wt), "--file", "src/calc.py",
                       "--find", "a + b", "--replace", "a - b", "--",
                       sys.executable, "-m", "unittest", "discover", "-s", "tests")
        self.assertEqual(r_caught.returncode, 0, r_caught.stdout + r_caught.stderr)
        self.assertIn("RESULT: CAUGHT (exit 1)", r_caught.stdout)
        self.assertIn("FAILED (failures=1)", r_caught.stdout)
        self.assertIn("CLEANUP: restored src/calc.py, worktree clean", r_caught.stdout)
        self.assertEqual((wt / "src/calc.py").read_text(), "def add(a, b):\n    return a + b\n")
        self.assertEqual(run("git", "status", "--porcelain", cwd=wt).stdout, "")

        # Reports NOT CAUGHT when tests pass despite break, and still restores cleanly.
        r_uncaught = run(sys.executable, str(plant), "--repo", str(wt), "--file", "src/calc.py",
                         "--line", "2", "--replace-line", "    return b + a", "--",
                         sys.executable, "-m", "unittest", "discover", "-s", "tests")
        self.assertEqual(r_uncaught.returncode, 0, r_uncaught.stdout + r_uncaught.stderr)
        self.assertIn("RESULT: NOT CAUGHT (exit 0)", r_uncaught.stdout)
        self.assertEqual((wt / "src/calc.py").read_text(), "def add(a, b):\n    return a + b\n")

        # Reports INCONCLUSIVE on timeout and restores cleanly.
        r_timeout = run(sys.executable, str(plant), "--repo", str(wt), "--file", "src/calc.py",
                        "--find", "a + b", "--replace", "a - b", "--timeout", "0.3", "--",
                        sys.executable, "-c", "import time; time.sleep(10)")
        self.assertEqual(r_timeout.returncode, 0, r_timeout.stdout + r_timeout.stderr)
        self.assertIn("RESULT: INCONCLUSIVE", r_timeout.stdout)
        self.assertEqual((wt / "src/calc.py").read_text(), "def add(a, b):\n    return a + b\n")

    def _make_worktree(self, name: str = "disposable-wt") -> Path:
        run("git", "checkout", "-qb", f"feat-{name}", cwd=self.p)
        wt = self.repo.tmp / name
        run("git", "worktree", "add", "--detach", "-q", str(wt), "HEAD", cwd=self.p)
        return wt

    def _wait_for_file(self, path: Path, timeout: float = 5.0) -> str:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if path.is_file():
                text = path.read_text()
                if text.endswith("\n"):
                    return text
            time.sleep(0.05)
        self.fail(f"timed out waiting for {path}")

    def _assert_dead(self, pid: int, timeout: float = 2.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.05)
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
        self.fail(f"process {pid} survived after plant-break.py exited")

    @unittest.skipUnless(hasattr(os, "killpg"), "POSIX process groups only")
    def test_plant_break_signals_kill_detached_group_restore_file_and_clean_temp_log(self) -> None:
        plant = self.p / ".agent-workflow/plant-break.py"
        wt = self._make_worktree("sig-wt")
        orig = (wt / "src/calc.py").read_text()
        priv_tmp = self.repo.tmp / "plant-tmp"
        priv_tmp.mkdir()
        env = {**os.environ, "TMPDIR": str(priv_tmp), "TEMP": str(priv_tmp), "TMP": str(priv_tmp)}

        sigs = [signal.SIGINT, signal.SIGTERM]
        if hasattr(signal, "SIGHUP"):
            sigs.append(signal.SIGHUP)

        child_code = (
            "import os, subprocess, sys, time\n"
            "grand = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
            "with open(sys.argv[1], 'w') as f:\n"
            "    f.write(f'{os.getpid()} {grand.pid}\\n')\n"
            "time.sleep(60)\n"
        )
        for sig in sigs:
            ready = self.repo.tmp / f"ready-{sig.name}.txt"
            pids: list[int] = []
            proc = subprocess.Popen(
                [sys.executable, str(plant), "--repo", str(wt), "--file", "src/calc.py",
                 "--find", "a + b", "--replace", "a - b", "--timeout", "30", "--",
                 sys.executable, "-c", child_code, str(ready)],
                env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            try:
                pids = [int(x) for x in self._wait_for_file(ready).split()]
                self.assertIn("a - b", (wt / "src/calc.py").read_text(), sig.name)
                proc.send_signal(sig)
                proc.communicate(timeout=10)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
            try:
                self.assertNotEqual(proc.returncode, 0, sig.name)
                for pid in pids:
                    self._assert_dead(pid)
            finally:
                for pid in pids:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except OSError:
                        pass
            self.assertEqual((wt / "src/calc.py").read_text(), orig, sig.name)
            self.assertEqual(run("git", "status", "--porcelain", cwd=wt).stdout, "", sig.name)
            self.assertEqual(list(priv_tmp.glob("plant-break-*.log")), [], sig.name)

    @unittest.skipUnless(hasattr(os, "killpg"), "POSIX process groups only")
    def test_plant_break_masks_second_signal_during_cleanup_and_reaps_after_sigkill(self) -> None:
        plant = self.p / ".agent-workflow/plant-break.py"
        wt = self._make_worktree("double-sig-wt")
        orig = (wt / "src/calc.py").read_text()
        priv_tmp = self.repo.tmp / "plant-tmp-double"
        priv_tmp.mkdir()
        env = {**os.environ, "TMPDIR": str(priv_tmp), "TEMP": str(priv_tmp), "TMP": str(priv_tmp)}

        # Child ignores SIGTERM so _kill_group must escalate to SIGKILL after KILL_WAIT; while
        # plant-break.py is in finally:/_kill_group, a second SIGTERM + SIGINT must not abort
        # cleanup or leave the file broken.
        stubborn = (
            "import os, signal, sys, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "with open(sys.argv[1], 'w') as f:\n"
            "    f.write(f'{os.getpid()}\\n')\n"
            "time.sleep(60)\n"
        )
        ready = self.repo.tmp / "ready-stubborn.txt"
        proc = subprocess.Popen(
            [sys.executable, str(plant), "--repo", str(wt), "--file", "src/calc.py",
             "--find", "a + b", "--replace", "a - b", "--timeout", "30", "--",
             sys.executable, "-c", stubborn, str(ready)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            child_pid = int(self._wait_for_file(ready).strip())
            proc.send_signal(signal.SIGTERM)
            time.sleep(0.25)
            proc.send_signal(signal.SIGTERM)
            proc.send_signal(signal.SIGINT)
            proc.communicate(timeout=15)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)

        self._assert_dead(child_pid)
        self.assertEqual((wt / "src/calc.py").read_text(), orig)
        self.assertEqual(run("git", "status", "--porcelain", cwd=wt).stdout, "")
        self.assertEqual(list(priv_tmp.glob("plant-break-*.log")), [])

        # Unit check that _kill_group itself reaps a SIGTERM-ignoring child after SIGKILL.
        import importlib.util
        spec = importlib.util.spec_from_file_location("_pb_mod", plant)
        pb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pb)
        child = subprocess.Popen(
            [sys.executable, "-c",
             "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"],
            start_new_session=True,
        )
        try:
            time.sleep(0.15)
            old_wait = pb.KILL_WAIT
            pb.KILL_WAIT = 0.2
            try:
                pb._kill_group(child)
            finally:
                pb.KILL_WAIT = old_wait
            self.assertIsNotNone(child.poll(), "_kill_group must reap proc after SIGKILL")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)

    def test_plant_break_cleans_temp_log_on_popen_oserror_and_early_return(self) -> None:
        plant = self.p / ".agent-workflow/plant-break.py"
        wt = self._make_worktree("log-cleanup-wt")
        orig = (wt / "src/calc.py").read_text()
        priv_tmp = self.repo.tmp / "plant-tmp-err"
        priv_tmp.mkdir()
        env = {**os.environ, "TMPDIR": str(priv_tmp), "TEMP": str(priv_tmp), "TMP": str(priv_tmp)}

        # Popen OSError (missing executable) must still restore target and delete temp log.
        r_err = subprocess.run(
            [sys.executable, str(plant), "--repo", str(wt), "--file", "src/calc.py",
             "--find", "a + b", "--replace", "a - b", "--", "/nonexistent-plant-break-cmd-xyz"],
            env=env, capture_output=True, text=True,
        )
        self.assertNotEqual(r_err.returncode, 0)
        self.assertEqual((wt / "src/calc.py").read_text(), orig)
        self.assertEqual(list(priv_tmp.glob("plant-break-*.log")), [])

        # Early `return 2` when `git diff --quiet` returns 0 must also delete temp log.
        import importlib.util
        import unittest.mock
        spec = importlib.util.spec_from_file_location("_pb_mod_early", plant)
        pb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pb)
        real_git = pb._git

        def fake_git(repo_path, *args):
            if args[:2] == ("diff", "--quiet"):
                return subprocess.CompletedProcess(["git"], 0, "", "")
            return real_git(repo_path, *args)

        with unittest.mock.patch.object(pb, "_git", side_effect=fake_git), \
                unittest.mock.patch.object(tempfile, "tempdir", str(priv_tmp)):
            code = pb.main(["--repo", str(wt), "--file", "src/calc.py",
                            "--find", "a + b", "--replace", "a - b", "--",
                            sys.executable, "-c", "pass"])
        self.assertEqual(code, 2)
        self.assertEqual((wt / "src/calc.py").read_text(), orig)
        self.assertEqual(list(priv_tmp.glob("plant-break-*.log")), [])


if __name__ == "__main__":
    unittest.main()
