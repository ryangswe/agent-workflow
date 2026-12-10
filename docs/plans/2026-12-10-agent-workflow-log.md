# agent-workflow: execution log

The log for `2026-12-10-agent-workflow.md`. It is public, so under the plan's §8 it records commands,
results and short summaries only. Home folders, other repositories' names and contents, dry-run
output from real repositories, and the owner's pre-run report stay in the owner's private records.

## 2026-12-10

- **Plan approved.** The owner approved draft 6, with the deny baseline on by default in
  Antigravity.
- **T2, the rename.**
  - The name `ryangswe/agent-workflow` was free (`gh repo view` found no such repository).
  - `gh repo rename agent-workflow` renamed the repository on GitHub.
  - Through the old address, `git ls-remote git@github.com:ryangswe/claude-workflow.git HEAD`
    returned main's head (3295357).
  - A fresh clone made from the old address, followed by `git fetch` in it, also worked.
  - The in-repo changes are in pull request 1.
  - Two of T2's success criteria need main to carry the new marketplace name, so they are checked
    after pull request 1 merges:
    - adding the marketplace and installing `workflow`;
    - running `sync` from the renamed checkout in one kit repository.
- **T3 and T4, pull request 2.** The managed text now names the instructions file, and every
  script reads the new layout first and the old one second. Seven new tests in `BothLayoutsTests`
  cover the guard, the workspace guard, `check.py`, `workflow-kit` and the Stop checks in either
  layout. `python3 -m unittest discover -s tests` ran 153 tests: OK.
- **Review of pull request 2.** A fresh reviewer found that T4's `sync --apply` check of the
  workspace guard was missing, that the guard's docstring still named only the old layout, and
  that a broken new file hid a good old one. It also found test gaps. All are fixed:
  - `sync --apply` now exits 1 while an installed workspace guard differs from the kit's.
  - A file that can't be read is skipped.
  - `init` refuses a repository in the new layout.
  - Six more tests cover the gaps, and the tests no longer compare against the user's own installed
    guard.

  The suite ran 159 tests: OK.
- **Re-review of pull request 2.** The reviewer confirmed all earlier findings fixed and found
  four more, now fixed:
  - The sync skill now tells agents to pass a `WORKSPACE` line to the owner and not act on it.
    The line itself says only the owner reinstalls the guard, from a merged kit commit.
  - When the kit is not a git checkout, the line names the guard by its sha256 in place of
    "unknown".
  - The usage block lists sync's `--hooks-dir`.
  - A lock that is not valid JSON stops `sync` and `status` with a clear message, not a traceback.

  Two more tests cover these. The suite ran 161 tests: OK.
- **T2, after pull request 1 merged.** Both remaining criteria passed, so T2 is complete.
  - In a throwaway Claude Code config folder, `claude plugin marketplace add
    ryangswe/agent-workflow` added the marketplace `agent-workflow`, and `claude plugin install
    workflow@agent-workflow` installed `workflow` at the merge commit.
  - A dry-run `workflow-kit sync` from the merged main, in one kit repository, exited 0 and listed
    the expected updates. It changed no file there.
- **Pull request 2 after the merge.** Pull request 1 was squash-merged, so main was merged into
  `both-layouts` and the plan files were taken from main. The suite ran 161 tests: OK.
- **No `agy` runs (decision 6 in the plan).** The owner decided that no session runs `agy`, and
  that they do the Antigravity part themselves in Antigravity with Gemini. T1 is the owner's, and
  the pre-run report is withdrawn. T8 to T11 are on hold until the owner says who builds them.
- **Pull request 4 goes ahead without `agy` (decision 6).** The owner chose that this session
  writes pull request 4's files from Antigravity's documentation, with no runs, and that the owner
  tests them in Antigravity in T11. T8, T9 and T11 are pending again, and T11 now includes the
  facts T1 would have checked.
- **Workspace guard reinstalled after pull request 2 (T4).** At the owner's request, after pull
  request 2 merged (4a089ac), `workflow-kit install-workspace-guard` ran from the main checkout at
  that commit. It replaced the guard script and kept the existing settings entry.
  `check-workspace-guard` then reported "wired, present and current". In a scratch kit repository
  on `main`, the reinstalled guard blocked an edit with the lock and config at either path, and
  allowed one on a feature branch. The copy it replaced let the edit through once they had moved.
