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
