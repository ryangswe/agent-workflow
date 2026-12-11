---
name: sync
description: Update the workflow kit's managed files (agents, skills, branch guard, workflow check, plan template) in the current repository to the kit's latest version, without overwriting local edits. Use when the owner asks to update or sync the workflow kit, or to see whether it is current.
---

# Update the workflow kit

1. On a feature branch at the repository root, run `workflow-kit status`. Each managed file is one
   of: `current`, `kit updated` (safe to take), `edited here` (kept as is), `both changed` or
   `untracked` (needs a merge), `missing` / `new in kit` (will be written).

2. Run `workflow-kit sync` (a dry run) and show the owner what would change. For every `REVIEW`
   file it prints a diff between the repository's copy and the kit's: merge the kit's
   improvements into the repository's copy by hand, keeping the local changes that were
   deliberate, and explain each merge to the owner. Then `workflow-kit resolve <path>` records
   that the repository has taken the kit's current version into account; until the kit changes
   that file again it reads `edited here`.

3. Run `workflow-kit sync --apply`. It writes the safe updates and records the new versions in
   `.agent-workflow/lock.json`. Files edited here stay untouched. It exits non-zero while any file
   still needs review, or while it prints a `WORKSPACE` line.

   A `WORKSPACE` line means the owner's workspace guard (in their own hooks folder, outside this
   repository) is out of date. Pass it on to the owner word for word and do nothing else about it:
   only the owner reinstalls that guard, from a merged kit commit.

   **The first sync with this kit moves the repository** from the older layout, where the kit's
   own files sat in `.claude/` (`.claude/workflow.lock.json`), to `.agent-workflow/`. It moves the
   lock, the config, the hooks, `check.py`, `gc.py` and the review checklists, and rewires the hooks
   in `.claude/settings.json`. Things to show the owner:
   - It moves nothing while an edited copy of the guard, the Stop checks or `check.py` can't read
     the new config path. Merge the kit's copy into it as the diff shows, then sync again.
   - An edited file is left at its old path and reported as changed in both: merge the edit into
     the new file, delete the old one, then `workflow-kit resolve <new path>`.
   - Small stubs stay at the three old script paths, so a CI job or hook command that still names
     them keeps working. `OLD PATH` lines list what still names an old path. Fix those in this
     branch, then run `workflow-kit drop-stubs`, which removes all three. Never `exclude` a stub:
     the owner's workspace guard reads an excluded guard path as the repository opting out.
   - A hook command the repository wrote itself gets a `REVIEW` line, and sync exits non-zero until
     it is fixed by hand.

   **Adding a tool.** `workflow-kit sync --apply --add-tool antigravity` (or `claude`) sets the
   repository up for a second tool: its own skills, agents and rules, its hook wiring, and any
   missing seeds. For Antigravity the wiring is the kit's `agent-workflow` group in
   `.agents/hooks.json`, which sync keeps at the kit's version. A hook the repository added inside
   that group gets a `REVIEW` line: move it to a group of the repository's own. It never changes
   an existing `CLAUDE.md`: when one exists, it says to run `workflow-kit split-instructions
   --apply`, which moves the text into `AGENTS.md`. Show the owner that step's list of lines that
   only concern one tool. Removing a tool isn't supported.

   A managed file the repository does not want (say, the `executor` agent): delete it and run
   `workflow-kit exclude <path>`, or sync will restore it. An `orphan` is a file the kit dropped:
   delete it if unused, then `exclude` it.

4. Run `python3 .agent-workflow/check.py`. A **new skill** from the kit fails it until
   `CLAUDE.md` names it (an unnamed skill is never opened): add the line the kit's `CLAUDE.md`
   skeleton for this level uses for it, and show the owner. Then commit the changed files by
   explicit path (`chore: sync the workflow kit`). Do not push unless the owner asks.

`CLAUDE.md`, the decisions record and `.agent-workflow/config.json` are the repository's own: sync
never changes them, except that the move carries the config across unchanged. If the kit's skeletons
gained a rule worth having, propose it to the owner as a `CLAUDE.md` edit.
