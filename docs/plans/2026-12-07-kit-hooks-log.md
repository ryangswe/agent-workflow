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
