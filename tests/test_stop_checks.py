"""Tests for the Stop checks hook (kit/files/.agent-workflow/hooks/stop-checks.py).

    python3 -m unittest tests.test_stop_checks

Each test copies the hook into a fresh temporary git repository whose checks read a tracked file,
`flag`: the check passes while it holds 0 and fails otherwise. Writing the flag stands in for a
session's edit. Standard library only; POSIX only, like the hook.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "plugins/workflow/kit/files/.agent-workflow/hooks/stop-checks.py"
SESSION = "sess-1"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout


@unittest.skipUnless(hasattr(os, "killpg"), "the hook runs on POSIX only")
class StopChecksTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")
        (self.repo / ".agent-workflow/hooks").mkdir(parents=True)
        self.hook = self.repo / ".agent-workflow/hooks/stop-checks.py"
        shutil.copy(HOOK, self.hook)
        self.runs = self.tmp / "runs.log"  # outside the repo: counting runs changes no fingerprint
        (self.repo / "flag").write_text("0\n")
        self.configure([self.flag_check()])
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "init")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    # --- helpers ---

    def flag_check(self, name: str = "tests", timeout: float = 20, extra: str = "") -> dict:
        command = (f"echo run >> {self.runs}; {extra}"
                   "python3 -c \"import sys; sys.exit(int(open('flag').read()))\"")
        return {"name": name, "command": command, "timeout_seconds": timeout}

    def configure(self, checks: list | None) -> None:
        cfg = {"branch_guard_exempt": []}
        if checks is not None:
            cfg["stop_checks"] = checks
        (self.repo / ".agent-workflow/config.json").write_text(json.dumps(cfg))

    def hook_run(self, command: str, payload: dict | str) -> subprocess.CompletedProcess:
        stdin = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run([sys.executable, str(self.hook), command], input=stdin,
                              capture_output=True, text=True, timeout=200)

    def baseline(self, file_path: Path | None = None) -> subprocess.CompletedProcess:
        target = file_path or self.repo / "flag"
        return self.hook_run("baseline", {"session_id": SESSION, "hook_event_name": "PreToolUse",
                                          "tool_name": "Edit", "tool_input": {"file_path": str(target)}})

    def stop(self, active: bool = False, **extra) -> subprocess.CompletedProcess:
        return self.hook_run("stop", {"session_id": SESSION, "hook_event_name": "Stop",
                                      "stop_hook_active": active, **extra})

    def flag(self, value: int) -> None:
        (self.repo / "flag").write_text(f"{value}\n")

    def run_count(self) -> int:
        return len(self.runs.read_text().splitlines()) if self.runs.exists() else 0

    def state_file(self) -> Path:
        rel = git(self.repo, "rev-parse", "--git-path", "claude-stop-checks").strip()
        return (self.repo / rel if not os.path.isabs(rel) else Path(rel)) / f"{SESSION}.json"

    def notice(self, result: subprocess.CompletedProcess) -> str:
        return json.loads(result.stdout)["systemMessage"] if result.stdout.strip() else ""

    # --- holding a session ---

    def test_a_check_that_passed_and_now_fails_holds_once_with_its_record(self) -> None:
        self.assertEqual(self.baseline().returncode, 0)
        self.flag(1)
        result = self.stop()
        self.assertEqual(result.returncode, 2)
        self.assertIn("$ echo run", result.stderr)
        self.assertIn("exit 1", result.stderr)
        self.assertIn("stopped on purpose", result.stderr)

    def test_a_reported_failure_does_not_hold_a_later_turn(self) -> None:
        self.baseline()
        self.flag(1)
        self.assertEqual(self.stop().returncode, 2)
        self.flag(3)  # another edit on a later turn; the check still fails
        result = self.stop()
        self.assertEqual(result.returncode, 0)
        self.assertIn("held the session once already", self.notice(result))

    def test_a_pass_then_a_new_break_holds_again(self) -> None:
        self.baseline()
        self.flag(1)
        self.assertEqual(self.stop().returncode, 2)
        self.flag(0)
        self.assertEqual(self.stop().returncode, 0)
        self.flag(2)
        self.assertEqual(self.stop().returncode, 2)

    def test_stop_hook_active_never_holds_but_still_runs_and_reports(self) -> None:
        self.baseline()
        self.flag(1)
        before = self.run_count()
        result = self.stop(active=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.run_count(), before + 1)
        self.assertIn("can hold a later turn", self.notice(result))
        self.flag(2)  # the check stayed known green, so a later turn can be held once
        self.assertEqual(self.stop().returncode, 2)

    # --- failures that were already there ---

    def test_a_failure_from_the_start_only_gets_a_notice(self) -> None:
        self.flag(1)
        git(self.repo, "commit", "-qam", "broken already")
        result = self.baseline()
        self.assertIn("already failing", self.notice(result))
        self.flag(2)
        result = self.stop()
        self.assertEqual(result.returncode, 0)
        self.assertIn("was failing before", self.notice(result))

    def test_a_pass_after_an_old_failure_makes_the_check_known_green(self) -> None:
        self.flag(1)
        git(self.repo, "commit", "-qam", "broken already")
        self.baseline()
        self.flag(0)
        self.assertEqual(self.stop().returncode, 0)
        self.flag(1)
        self.assertEqual(self.stop().returncode, 2)

    def test_state_older_than_twelve_hours_is_not_trusted(self) -> None:
        self.baseline()
        state = json.loads(self.state_file().read_text())
        state["updated"] = time.time() - 13 * 3600
        self.state_file().write_text(json.dumps(state))
        self.flag(1)
        self.assertEqual(self.stop().returncode, 0)

    # --- when nothing runs ---

    def test_an_unchanged_checkout_runs_nothing(self) -> None:
        self.baseline()
        before = self.run_count()
        self.assertEqual(self.stop().returncode, 0)
        self.assertEqual(self.run_count(), before)

    def test_edits_to_untracked_and_binary_files_change_the_fingerprint(self) -> None:
        self.baseline()
        (self.repo / "new.txt").write_text("a")
        self.stop()
        before = self.run_count()
        time.sleep(0.01)
        (self.repo / "new.txt").write_text("ab")
        self.stop()
        self.assertEqual(self.run_count(), before + 1)
        (self.repo / "blob.bin").write_bytes(b"\x00\x01\x02")
        git(self.repo, "add", "blob.bin")
        git(self.repo, "commit", "-qm", "blob")
        self.stop()
        before = self.run_count()
        (self.repo / "blob.bin").write_bytes(b"\x00\x01\x03")
        self.stop()
        self.assertEqual(self.run_count(), before + 1)

    def test_no_baseline_means_no_run(self) -> None:
        self.flag(1)
        result = self.stop()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.run_count(), 0)

    def test_an_edit_in_a_worktree_inside_the_checkout_starts_no_baseline(self) -> None:
        wt = self.repo / ".claude/worktrees/x"
        git(self.repo, "worktree", "add", "-q", "-b", "x", str(wt))
        result = self.baseline(wt / "flag")
        self.assertEqual(result.returncode, 0)
        self.assertFalse(self.state_file().exists())
        self.assertEqual(self.run_count(), 0)

    def test_no_config_bad_json_and_bad_arguments_exit_0(self) -> None:
        self.configure(None)
        self.assertEqual(self.baseline().returncode, 0)
        self.assertFalse(self.state_file().exists())
        self.assertEqual(self.hook_run("stop", "not json").returncode, 0)
        self.assertEqual(self.hook_run("baseline", "[]").returncode, 0)
        self.assertEqual(self.hook_run("other", "{}").returncode, 0)
        self.configure([{"name": "x"}])  # malformed: no command
        self.assertEqual(self.baseline().returncode, 0)
        self.assertFalse(self.state_file().exists())

    def test_outside_git_it_exits_0(self) -> None:
        loose = self.tmp / "loose/.agent-workflow/hooks"
        loose.mkdir(parents=True)
        shutil.copy(HOOK, loose / "stop-checks.py")
        (self.tmp / "loose/.agent-workflow/config.json").write_text(json.dumps({"stop_checks": [self.flag_check()]}))
        result = subprocess.run([sys.executable, str(loose / "stop-checks.py"), "stop"],
                                input=json.dumps({"session_id": SESSION}), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

    def test_background_tasks_skip_with_a_notice(self) -> None:
        self.baseline()
        self.flag(1)
        result = self.stop(background_tasks=[{"id": "b1"}])
        self.assertEqual(result.returncode, 0)
        self.assertIn("background tasks", self.notice(result))

    def test_a_stop_while_another_run_holds_the_lock_exits_0(self) -> None:
        self.baseline()
        self.flag(1)
        lock = self.state_file().with_suffix(".lock")
        sleeper = subprocess.Popen(["sleep", "30"])
        try:
            lock.write_text(str(sleeper.pid))
            before = self.run_count()
            self.assertEqual(self.stop().returncode, 0)
            self.assertEqual(self.run_count(), before)
        finally:
            sleeper.kill()
            sleeper.wait()
        lock.unlink()
        self.assertEqual(self.stop().returncode, 2)

    def test_an_empty_lock_that_is_still_being_written_counts_as_held(self) -> None:
        self.baseline()
        self.flag(1)
        lock = self.state_file().with_suffix(".lock")
        lock.write_text("")
        self.assertEqual(self.stop().returncode, 0)
        old = time.time() - 60
        os.utime(lock, (old, old))  # an empty lock left behind long ago is taken over
        self.assertEqual(self.stop().returncode, 2)

    def test_stale_state_and_an_edit_take_a_fresh_baseline(self) -> None:
        self.baseline()
        state = json.loads(self.state_file().read_text())
        state["updated"] = time.time() - 13 * 3600
        self.state_file().write_text(json.dumps(state))
        before = self.run_count()
        self.baseline()
        self.assertEqual(self.run_count(), before + 1)
        self.assertGreater(json.loads(self.state_file().read_text())["updated"], time.time() - 60)

    def test_a_second_baseline_waits_for_the_first(self) -> None:
        self.configure([self.flag_check(extra="sleep 2; ")])
        first = subprocess.Popen([sys.executable, str(self.hook), "baseline"], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        payload = json.dumps({"session_id": SESSION, "tool_input": {"file_path": str(self.repo / "flag")}})
        first.stdin.write(payload)
        first.stdin.close()
        time.sleep(0.5)
        second = self.hook_run("baseline", payload)
        first.wait(timeout=60)
        first.stdout.close()
        first.stderr.close()
        self.assertEqual(second.returncode, 0)
        self.assertEqual(self.run_count(), 1)
        self.assertTrue(self.state_file().exists())

    # --- the checks themselves ---

    def test_a_timeout_kills_the_group_and_does_not_hold(self) -> None:
        self.baseline()
        self.configure([self.flag_check(timeout=1, extra="sleep 30; ")])
        git(self.repo, "commit", "-qam", "config")  # the hook runs the commands saved at baseline
        state = json.loads(self.state_file().read_text())
        state["checks"] = [self.flag_check(timeout=1, extra="sleep 30; ")]
        state["results"] = {state["checks"][0]["command"]: "green"}
        self.state_file().write_text(json.dumps(state))
        self.flag(1)
        started = time.time()
        result = self.stop()
        self.assertLess(time.time() - started, 15)
        self.assertEqual(result.returncode, 0)
        self.assertIn("timed out", self.notice(result))

    def test_a_timeout_also_ends_the_checks_child_processes(self) -> None:
        pid_file = self.tmp / "grandchild.pid"
        self.configure([self.flag_check(timeout=1, extra=f"sleep 30 & echo $! > {pid_file}; wait; ")])
        self.assertEqual(self.baseline().returncode, 0)
        pid = int(pid_file.read_text())
        time.sleep(0.5)
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_a_child_that_keeps_the_output_open_does_not_keep_the_hook_waiting(self) -> None:
        self.configure([self.flag_check(extra="(sleep 30 &); ")])
        self.flag(0)
        started = time.time()
        self.assertEqual(self.baseline().returncode, 0)
        self.assertLess(time.time() - started, 15)

    def test_a_check_that_writes_a_visible_file_is_named(self) -> None:
        self.configure([self.flag_check(name="writer", extra="date > out.txt; ")])
        git(self.repo, "commit", "-qam", "writer")
        self.baseline()
        self.flag(0)
        (self.repo / "edit.txt").write_text("x")
        result = self.stop()
        self.assertIn("writer changed files git can see", self.notice(result))

    def test_a_config_changed_after_the_baseline_runs_the_saved_commands(self) -> None:
        self.baseline()
        self.configure([{"name": "tests", "command": "exit 7", "timeout_seconds": 5}])
        result = self.stop()
        self.assertEqual(result.returncode, 0)  # the saved command still passes
        self.assertIn("stop_checks changed during this session", self.notice(result))

    def load_hook(self):
        spec = importlib.util.spec_from_file_location("stop_checks_under_test", self.hook)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_a_failing_fingerprint_still_saves_the_baseline_and_counts_as_changed(self) -> None:
        mod = self.load_hook()

        def broken():
            raise RuntimeError("git timed out")

        mod.fingerprint = broken
        payload = {"session_id": SESSION, "tool_input": {"file_path": str(self.repo / "flag")}}
        for _ in range(3):
            mod.cmd_baseline(payload, time.time())
        self.assertEqual(self.run_count(), 1)
        self.assertTrue(self.state_file().exists())
        self.flag(1)
        self.assertEqual(mod.cmd_stop({"session_id": SESSION}, time.time()), 2)

    def test_timeouts_over_the_cap_are_scaled_down(self) -> None:
        spec = importlib.util.spec_from_file_location("stop_checks", HOOK)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        checks = [{"timeout_seconds": 100}, {"timeout_seconds": 100}]
        timeouts, scaled = mod.budgets(checks, 1000)
        self.assertTrue(scaled)
        self.assertEqual(timeouts, [mod.PER_CHECK_SECONDS] * 2)  # each one capped first
        self.assertAlmostEqual(sum(timeouts), mod.CAP_SECONDS)
        timeouts, scaled = mod.budgets([{"timeout_seconds": 50}] * 3, 1000)
        self.assertAlmostEqual(sum(timeouts), mod.CAP_SECONDS)  # then the total
        timeouts, scaled = mod.budgets(checks, 30)  # slow git calls left 30 s before the deadline
        self.assertAlmostEqual(sum(timeouts), 30)
        timeouts, scaled = mod.budgets([{"timeout_seconds": 10}], 1000)
        self.assertEqual((timeouts, scaled), ([10], False))
        self.configure([self.flag_check(name="a", timeout=100), self.flag_check(name="b", timeout=100)])
        self.assertIn("cut to fit the time cap", self.notice(self.baseline()))

    def test_home_folder_paths_are_shortened(self) -> None:
        home = os.path.expanduser("~")
        self.baseline()
        self.configure([{"name": "tests", "command": f"echo {home}/x; exit 1", "timeout_seconds": 5}])
        state = json.loads(self.state_file().read_text())
        state["checks"] = [{"name": "tests", "command": f"echo {home}/x; exit 1", "timeout_seconds": 5}]
        state["results"] = {state["checks"][0]["command"]: "green"}
        self.state_file().write_text(json.dumps(state))
        self.flag(1)
        result = self.stop()
        self.assertEqual(result.returncode, 2)
        self.assertIn("~/x", result.stderr)
        self.assertNotIn(home + "/x", result.stderr)


if __name__ == "__main__":
    unittest.main()
