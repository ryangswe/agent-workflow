# Kit hooks: execution log

The plan is `2026-12-07-kit-hooks.md`.

## 2026-12-08: T1, the contract checks

- **A session doesn't run the hooks of a repository it didn't start in.** In a session started in
  the owner's workspace folder, a Write to a file inside a scratch git repository with its own
  `.claude/settings.json` (PreToolUse, SessionStart and Stop hooks that log their input) ran none
  of that repository's hooks. This settles the open question in the plan's contract section, and
  section 5's gap is as described.
- **The rest could not be run.** Those checks need `claude -p` sessions, and the CLI's own sign-in
  on the owner's machine had expired, so they weren't run. They cover `stop_hook_active` after a
  continued turn with tool calls, `session_id` and `source` across a resume and a compaction, the
  contents of `background_tasks`, and `$CLAUDE_PROJECT_DIR` in a desktop worktree session. The
  build doesn't depend on any of them:
  - A check holds the session at most once until it passes again, whatever `stop_hook_active`
    says.
  - State older than twelve hours is not trusted, whatever happens to `session_id`.
  - A non-empty `background_tasks` only skips the run, with a notice.
  - The hook watches the checkout whose settings loaded it, which is the folder its script sits in.

  T6's live check covers the first two in a real session.

## 2026-12-08: T3 to T5, pull request 2

- **One deviation, in T3.** A session with no baseline (no file-tool edit in the checkout) runs
  nothing at Stop, rather than reporting. Section 1's "Limits" says so.
- **The README** gained a "Stop checks" section and the workspace guard's install steps.
- **Review.** A fresh reviewer planted seven breaks. Six were caught. The seventh removed a
  near-redundant check for bare repositories and submodules. It returned CHANGES_REQUIRED with one
  Major finding. When the fingerprint failed, the baseline saved no state, so every later edit
  ran the full checks again. I reproduced it as a failing test, then made a failed fingerprint
  count as "changed", as section 1 says. The reviewer's six Minor findings were fixed in the same
  commit, each with a test:
  - an empty lock still being written now counts as held;
  - the owner's 60-second limit per check is enforced by the hook and by `check.py`;
  - a hand-written hook for an excluded script is reported;
  - the install writes through a linked settings file and refuses malformed `hooks` cleanly;
  - each check's timeout is capped by the time left before the deadline, and a timeout is shown to
    end the check's child processes;
  - notices are worded for checks that have never passed, and other notices reach stderr on a hold.
- **Second read.** The reviewer confirmed the fixes and passed the change.
