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
- **T5, the move (pull request 3).** The kit's own files now live in `.agent-workflow/`, and the
  first `sync --apply` with this kit moves a repository there. `MoveTests` covers each of T5's
  success criteria.
  - **How the build differs from the plan's wording.**
    - "legacy" is one flag on the lock, not a mark on each stub's entry. Each value in `files`
      stays a plain sha256.
    - Edited files that the move leaves at their old path are listed under a new optional lock key,
      `moved`.
    - The check for an edited script asks whether the copy names `.agent-workflow`, not whether its
      hash matches pull request 2's. This accepts exactly the copies that can read the new config:
      pull request 2's version, edits on top of it, and copies merged by hand.
    - `gc.py` doesn't read the config, so only the guard, the Stop checks and `check.py` are
      checked.
  - **Stubs go together, through `drop-stubs`.** Writing the move turned up a hazard. The workspace
    guard installed after pull request 2 treats an excluded `.claude/hooks/guard-default-branch.py`
    as the repository opting out of the guard. Excluding the guard's stub would therefore have
    turned the workspace guard off for that repository. So `exclude` now refuses a stub path, and
    `workflow-kit drop-stubs` removes all three once no tracked line names an old path. The hook
    wiring now looks only at the new paths when it decides what is excluded.
  - **A dry run and an apply on a copy of one real kit repository** (a fresh clone, on a new
    branch). The dry run exited 0 and changed nothing. `sync --apply` exited 0: it moved five files
    and the config, wired the hooks at their new paths, added the ask rule, wrote the three stubs,
    and listed 11 tracked lines that name old paths. The repository's own `check.py` then passed,
    and a second `sync --apply` exited 0 and changed nothing.
- **Review of T5.** A fresh reviewer synced repositories made by three earlier kits and found two
  major bugs, both now fixed and tested:
  - `drop-stubs` could never succeed once the lock was committed, because the lock's own keys name
    the old paths. The lock, dated plans and the decisions archive are no longer listed as OLD PATH
    lines. Those are records, and rewriting them shouldn't block anything.
  - A sync cut short partway left a repository half-moved, and the next run took the stubs for
    edited scripts. Old files are now removed only after the new ones are written and before the
    lock is, and a stub already at an old path counts as unedited.
  - The smaller findings are fixed too:
    - a dry run no longer lists hook commands it would rewrite, or seeds a config it would move;
    - `drop-stubs` refuses when git can't list the lines;
    - diffs of files that aren't UTF-8 no longer crash.
  - **Kept as they are, and reported to the owner:**
    - Stubs go to every moved repository, including one whose old lock lacked the Stop checks.
      That stub is harmless.
    - Every `REVIEW` note about a hook now exits non-zero, as the plan says. A repository that
      deliberately keeps its own guard matcher or command gets exit 1 from every sync.
  - A rerun on a fresh copy of the real repository, with the lock committed, listed six lines that
    still name old paths, and none from the lock.
- **T6, tools.** The lock's `tools` (a missing field means Claude Code alone), `init --tools`,
  `sync --add-tool`, the tools in `status`, and manifest entries that name tools, are rendered, or
  are a seed variant. Every command reads a kit file through `entry_bytes()`. `ToolsTests` covers
  T6's criteria.
- **T7, instructions, rules and skill copies.** These are built from Antigravity's documentation
  (decision 6), and the owner's tests in T11 check them.
  - New seeds: tool-neutral `AGENTS.md` seeds, and a short `CLAUDE.md` that imports them.
  - Antigravity gets the always-on rule, rendered with a `trigger: always_on` header, the
    decisions-index rule (`@[decisions index](../../docs/decisions.md)`) and copies of the skills.
  - `split-instructions` is new.
  - `check.py` gains these rules: the instruction files for each set of tools, Antigravity's
    24,000-byte cut with includes expanded, identical skill copies, and known `trigger:` values.
  - `InstructionsTests` covers T7's criteria. The suite ran OK.
- **Re-review of pull request 3.** The reviewer confirmed that findings 1 to 4 and 7 are fixed,
  and that T6 and T7 meet their spec. It ran the new `check.py` read-only against the seven kit
  repositories, and all seven passed. It found four minor problems, all now fixed and tested:
  - A Claude-only repository with another tool's `.agents/` folder failed `check.py`. The
    `.agents/` checks now run only when the lock names Antigravity.
  - A dry run hid a hand-changed hook command that the apply then listed. The filter now compares
    the whole command.
  - Only a closed dated plan, and its log, counts as a record. An open plan's lines are listed,
    because someone may still follow its steps.
  - The note after `--add-tool` now says `check.py` fails until the split. When `AGENTS.md`
    already exists, it says to merge by hand.

  The suite ran OK.
- **Pull request 3 merged.** The owner merged it. Before the sync asks went out, a dry run and an
  apply of the move ran on a scratch clone of each of the seven kit repositories' default branches.
  `check.py` passed in all seven. Two need a hand step, which their asks give: one wires the guard
  with a command it wrote itself, and one has an edited `gc.py`. The asks went out the same day,
  after a fresh review of their text, and they replace the older sync asks for the same
  repositories. T5 to T7 are complete.
- **Antigravity's documentation, read for pull request 4.** The hooks, subagents, rules,
  permissions and headless CLI pages were read again, and rulesync's Antigravity code was used as a
  cross-check (decision 6: nothing was run). What pull request 4 relies on:
  - `.agents/hooks.json` is a map of named groups. `PreToolUse` takes matcher groups, and `Stop`
    takes a flat list of handlers. A handler has `type`, `command` and `timeout` in seconds (default
    30). The matcher is a regular expression on the tool name.
  - A hook answers on stdout with a required `decision`. A non-zero exit is logged and ignored, so
    a crashed hook fails open. Empty or non-JSON stdout, and a timeout, are not documented.
  - The documented tools are `read_file`, `write_file`, `edit_file`, `run_command` and
    `search_web`, among others. The path argument is `Path`, and whether it is absolute is not
    documented. The app may still send older names (`view_file`, `write_to_file`,
    `replace_file_content`), so the hooks' matchers include them.
  - `Stop` reads `continuationActive`. `{"decision": "continue", "reason": …}` keeps the agent
    working, and any other decision lets it stop.
  - No project variable for the repository's folder is documented, and the folder a workspace hook
    starts in isn't either. rulesync saw it start in `.agents/`. So the command finds the checkout
    with `git rev-parse --show-toplevel`, which works from any folder inside it.
  - Antigravity documents no project-level deny list file, so the guard enforces the deny baseline,
    as the plan's fallback says.
  - In a headless run, an approval it can't get is refused and the run goes on.
- **T8, agents from one source.** The five agents' sources are `kit/roles/<name>.md`. The Claude
  Code renderer reproduces pull request 3's files byte for byte, and a test pins their hashes. The
  Antigravity renderer writes `subagent: true`, `mainAgent: false`, `model` from the tier, and
  `tools` from the access, using only documented tool names. Descriptions are written as JSON
  strings, so one with a colon stays valid YAML.
- **T9, hooks.** Both hook scripts take `--format antigravity`. They always exit 0 and print one
  JSON answer on stdout, and they send notices to stderr. The guard answers `deny` for the branch
  rules and the deny baseline (with the same opt-out list), `ask` for edits under `.agent-workflow/`,
  and `allow` otherwise. The Stop checks hold with `continue` and the check's record. `workflow-kit`
  writes the `agent-workflow` group into `.agents/hooks.json`, keeps every other group, drops an
  excluded hook, keeps the group's `enabled` setting, and reports a group changed by hand. The new
  tests feed the documented payloads, run the wired command from the root, from `.agents/` and from
  a subfolder, and check a worktree. The existing Claude Code hook tests pass unchanged. The guard's
  bytes change, so the owner reinstalls the workspace guard after this merges (T10).
- **Review of pull request 4.** A fresh reviewer checked the diff against the saved documentation
  and planted six breaks. It found no Critical problems and two Major ones, each reproduced as a
  failing test before the fix:
  - Antigravity also calls `Stop` when the user cancels, on an error and at a limit, and while it
    isn't fully idle. The Stop checks could send a cancelled session back to work. They now run
    only for a turn that ended on its own (`terminationReason` `NO_TOOL_CALL`) while Antigravity is
    fully idle.
  - The kit recognised only today's exact group, so any later fix to a matcher or timeout would have
    turned every repository into a `REVIEW`. The kit now rewrites its group whenever every hook in
    it is a kit hook, and reports a group that also holds a hook the repository added.

  Of the minor findings, these are fixed:
  - The wired command checks that `python3` exists before it runs it.
  - A test ties the matchers to the scripts' tool sets.
  - The two broken-file `REVIEW` cases are tested.
  - Edits to `.agent-workflow/` get `force_ask`, which ignores an earlier "Always Allow", as Claude
    Code's ask rule does over its allow rules.
  - The agents get `manage_task` with the shell, as Antigravity's own importer gives them.
  - The guard honours `run_command`'s older `Cwd` argument.

  These are left for the owner's checks in T11:
  - The shared instructions name the `Explore` agent, which is `explore` in Antigravity.
  - The agents' prompts say "Bash".
  - Antigravity's own deny on reading a file also covers writing it, and the guard doesn't deny
    writing the `.env` files.
- **Hashes of rendered files.** At the Agentic workflow lead's request, every manifest entry the
  kit renders records the hash of its output in `sha256`, so a reader that can't run the kit can
  still compare. A test fails when a renderer's output and its hash disagree.
- **Pull request 4 merged; T10.** The owner merged pull request 4, so T8 and T9 are complete. At
  the owner's request, the workspace guard was reinstalled from the merged commit with
  `workflow-kit install-workspace-guard`. `check-workspace-guard` then reported it wired, present
  and current. In a scratch kit repository, the installed copy with `--workspace` blocked an edit on
  `main` (exit 2) and allowed it on a feature branch (exit 0). The owner's live check in Antigravity
  (T11) is next.
- **T1 facts, checked by the owner in Antigravity.** The owner ran these in scratch repositories
  (decision 6: no session ran `agy`).
  - **Tools.** The session's tools are `read_file`, `write_file` and `edit_file`, each with an
    absolute `Path`, and `run_command`, `manage_task`, `search_web`, `run_workflow` and others. The
    older names (`view_file`, `write_to_file`, `replace_file_content`, `create_file`) don't exist
    in Antigravity 2.0. The kit's matchers still include them, which is harmless.
  - **Hook folder.** A workspace hook starts in the `.agents/` folder that holds `hooks.json`. That
    holds for a session started at the root and for one started in a subfolder. So
    `git rev-parse --show-toplevel` finds the checkout, as the plan assumed. A change to
    `hooks.json` reaches only sessions started after it.
  - **Failures.** A hook that exits 0 with nothing on stdout lets the call go ahead. So does one that
    times out, without hanging.
  - **Headless and subagents.** Hooks run in `agy -p` runs and for subagents' calls. In `agy -p`, a
    `force_ask` is refused and the run exits 0. `--dangerously-skip-permissions` overrides `ask` and
    `force_ask` but not `deny`.
  - **Stop.** `{"decision": "allow"}` lets the session stop normally, and the Stop hook doesn't fire
    again for that stop.
  - **Worktrees.** A subagent started with workspace `branch` or `share` works in a worktree under
    `~/.gemini/antigravity-cli/worktrees/<conversation>/`, on a new branch named after the subagent.
    Both the worktree's hooks and the parent repository's hooks run for each of its calls, each
    from its own `.agents/` folder. The kit's guard judges only its own checkout, so the parent's
    copy lets the worktree's calls through and the worktree's copy judges its own branch. A new test
    pins this.
  - **Permissions.** No project-level permissions file is documented. Project permissions live in
    the app's settings. So the guard keeps enforcing the deny baseline.
  - **Agent names.** Antigravity finds a subagent by its exact name. `Explore` failed while
    `explore` worked, and the shared instructions say `Explore`. Subagents with `manage_task` and
    `search_web` in their tools started without hanging.
- **T11, the owner's checks in Antigravity.** In a scratch repository synced with the kit, every
  check passed:
  - On `main`, the guard refused an edit, a `git commit` through `run_command` and a push to `main`,
    even under `--dangerously-skip-permissions`. On a feature branch, the edit went through.
  - An edit to `.agent-workflow/config.json` hit `force_ask`, which a headless run refuses. An
    edit to another file in the same run went through.
  - A 33-second Stop check, broken after a green baseline, held the session once with `continue`.
    The 180-second timeout applied, not the 30-second default, and the session then stopped without
    looping.
  - All four kit skills and all five kit subagents were listed. A skill was read and a subagent was
    run.
  - With no tools, the session quoted a line of the decisions index and a line of the
    unattended-agent rule. So both always-on rules load.
  - A handoff written in Antigravity was picked up by Claude Code, and the other way round. Each
    side committed, and `check.py` passed.

  Two checks needed no Antigravity session, and this session ran them with the merged kit. A
  repository made with `--tools antigravity` has no `.claude/` folder and passes `check.py`. A dry
  run on a fresh copy of one kit repository showed the move and the kit's text updates, and nothing
  for Antigravity. That matches a Claude-only repository after pull requests 3 and 4. Its full
  output is in the owner's private records. No check was skipped.
- **Pull request 5, the fixes from T11.**
  - The Antigravity agent for `explore` is now named `Explore`, the same as in Claude Code and in
    the shared instructions. The role's neutral name is `Explore`, and Claude Code's file is
    unchanged.
  - The README gains the facts above and one known gap: the guard doesn't see `run_workflow`,
    which runs a script file.
  - The owner rechecks that Antigravity starts `Explore` by that name.
- **T11 complete.** After pull request 5 merged, the owner's scratch repository was synced with the
  merged kit. Only `.agents/agents/explore.md` changed, to `name: Explore`. In a new Antigravity
  session there, a call to start the subagent named `Explore`, written exactly that way, ran it, and
  it returned its result. Before the fix, the same call had failed with "not found". The plan's last
  step is the owner's move of the local folder (T2), after the open sync asks no longer need the old
  path.
- **The local folder (T2).** Five of the seven kit repositories had synced: RiftSight,
  cardvision-hq, jepa-scope, plica and vantle. The owner gave the go for the move. The Agentic workflow lead
  was told first. No session or process was working in the folder, and no setting, hook,
  scheduled task or tool outside the repository named its path. The checkout moved to
  `~/Workspace/agent-workflow`. A plain `git worktree repair` relinked none of the seven worktrees
  inside it. `git worktree repair <each worktree's path>` relinked them all. `git fetch`, a
  dry-run sync from the new path, and `check-workspace-guard` all worked afterwards. The two open
  sync asks now name the new path. The plan is done, and its completion summary is above.
