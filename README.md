# agent-workflow

This repository was called `claude-workflow` until 2026-12-10. GitHub redirects the old name, so
existing clones and links keep working. If you added the plugin marketplace under the old name, see
"Install the plugin" below.

A repo-committed agentic workflow for coding agents, extracted from RiftSight: agent roles with
fixed hand-off formats, review gates, a decisions record and plans, and a check that keeps them
honest. It works with Claude Code and with Google's Antigravity, alone or together. The Antigravity
side was written from Antigravity's documentation and is being checked in real sessions, under
[docs/plans/2026-12-10-agent-workflow.md](docs/plans/2026-12-10-agent-workflow.md).

The kit's files are **copied into each repository and committed**. That is the point: committed
`.claude/` files and `CLAUDE.md` load everywhere the repository goes — local sessions, cloud
sessions, CI and collaborators — whereas a plugin alone does not load in cloud sessions. The
plugin here is only the convenient way to copy the kit in and keep it updated.

## How it works

### Full: one lead, many bounded workers

The lead is the session you talk to. It owns the goal, the plan, integration and every exchange
with you. Workers get one bounded task each and answer in a fixed format, so the lead reads a
short report instead of a whole transcript.

```mermaid
%%{init: {"flowchart": {"curve": "step", "nodeSpacing": 40, "rankSpacing": 50, "padding": 14, "wrappingWidth": 260}}}%%
flowchart TB
  goal(["You describe the goal"]):::you
  lead["<b>Lead session</b><br/>Opus · plans, routes, integrates"]:::lead
  planner["<b>planner</b> · Fable<br/>designs the plan"]:::agent
  plan["<b>docs/plans/…md</b><br/>tasks · gates · next step"]:::file
  approve{{"You approve the plan"}}:::you
  task["<b>Lead hands out a task</b><br/>own worktree when in parallel"]:::lead
  executor["<b>executor</b> · Sonnet<br/>does one task, reports back"]:::agent
  explore["<b>Explore</b> · Haiku<br/>quick lookups"]:::agent
  architect["<b>architect</b> · Fable<br/>judgement call"]:::agent
  checkpoint["<b>/checkpoint</b><br/>tests · build · workflow check"]:::check
  rootcause["<b>reviewer</b> · Opus<br/>root-cause read"]:::agent
  review["<b>reviewer</b> · Opus<br/>fresh eyes on the whole diff"]:::agent
  closeout["<b>Close out</b><br/>plan status · decisions"]:::file
  merge{{"You merge"}}:::you

  goal --> lead
  lead -- "big change" --> planner
  planner --> plan --> approve --> task
  lead -- "small change" --> task
  task --> executor
  lead -.- explore
  executor -- "escalates or blocked" --> architect
  architect -- "re-plan" --> planner
  executor -- "success" --> checkpoint
  checkpoint -- "same error twice" --> rootcause
  rootcause --> task
  checkpoint -- "passes: commit, next task" --> task
  checkpoint -- "all tasks done" --> review
  review --> closeout --> merge

  classDef you fill:#fff4d6,stroke:#b7791f,stroke-width:2px,color:#5c3d00
  classDef lead fill:#e6ecfb,stroke:#2f5bd3,stroke-width:2px,color:#16244d
  classDef agent fill:#efe6fb,stroke:#7c4dcc,stroke-width:2px,color:#36195f
  classDef check fill:#e3f4e8,stroke:#2e8b57,stroke-width:2px,color:#123f25
  classDef file fill:#f3f4f6,stroke:#6b7280,stroke-width:2px,color:#1f2937
  classDef muted fill:#ffffff,stroke:#9ca3af,stroke-width:1px,stroke-dasharray:4 3,color:#4b5563
```

At either level, a small change (a few files, easy to revert, no shared contract, security or
product-behaviour change) takes a short lane: branch, `/checkpoint`, one review, a pull request
whose description ends with the checkpoint's check records and a `Decision:` line if one was made.
No plan, no decisions-record entry, no closeout. The ceremony is for work that can go wrong
expensively, not for every edit.

Each agent's model and effort come from its agent file's `model:` and `effort:` lines; the lead
runs on Opus.

### Light: one session, guard rails around it

No planner or executors. The session does the work itself and keeps the same checks: the branch
guard, `/checkpoint`, the two-strikes rule, an independent review and the decisions record.

```mermaid
%%{init: {"flowchart": {"curve": "step", "nodeSpacing": 40, "rankSpacing": 50, "padding": 14, "wrappingWidth": 260}}}%%
flowchart TB
  goal(["You describe the task"]):::you
  branch["<b>Session on a branch</b><br/>edits on main are blocked"]:::lead
  step["<b>Work one step</b>"]:::lead
  explore["<b>Explore</b> · Haiku<br/>quick lookups"]:::agent
  checkpoint["<b>/checkpoint</b><br/>tests · build · workflow check"]:::check
  rootcause["<b>reviewer</b> · Opus<br/>root-cause read"]:::agent
  more{"More to do?"}:::lead
  handoff["<b>/handoff</b><br/>saves state in the repo"]:::check
  review["<b>reviewer</b> · Opus<br/>fresh eyes on the diff"]:::agent
  decisions["<b>docs/decisions.md</b><br/>record what a later session<br/>could reopen"]:::file
  merge{{"You merge"}}:::you

  goal --> branch --> step
  step -.- explore
  step --> checkpoint
  checkpoint -- "same error twice" --> rootcause
  rootcause --> step
  checkpoint -- "passes: commit" --> more
  more -- "yes" --> step
  more -- "stopping for now" --> handoff
  more -- "done" --> review
  review --> decisions --> merge

  classDef you fill:#fff4d6,stroke:#b7791f,stroke-width:2px,color:#5c3d00
  classDef lead fill:#e6ecfb,stroke:#2f5bd3,stroke-width:2px,color:#16244d
  classDef agent fill:#efe6fb,stroke:#7c4dcc,stroke-width:2px,color:#36195f
  classDef check fill:#e3f4e8,stroke:#2e8b57,stroke-width:2px,color:#123f25
  classDef file fill:#f3f4f6,stroke:#6b7280,stroke-width:2px,color:#1f2937
  classDef muted fill:#ffffff,stroke:#9ca3af,stroke-width:1px,stroke-dasharray:4 3,color:#4b5563
```

[docs/workflow.md](docs/workflow.md) covers the rest: where a session's knowledge lives (CLAUDE.md,
decisions, plans, handoffs), when to hand off, and how an unattended run survives a compaction.

## Levels

| | light | full |
|---|---|---|
| `CLAUDE.md` skeleton (seeded) | short | adds orchestration, the lead's model, closeout |
| Branch guard hook (no edits, commits or pushes on `main`/`master`) | ✓ | ✓ |
| Stop checks hook (holds a session that broke a check which passed earlier; off until configured) | ✓ | ✓ |
| Deny baseline in `.claude/settings.json`, and in the guard for Antigravity (force-push, `sudo`, reading local and production `.env` files) | ✓ | ✓ |
| `reviewer` (Opus) and `Explore` (Haiku) agents | ✓ | ✓ |
| Review checklists (`.agent-workflow/review-checklists.md`: seven checklists the reviewer picks from) | ✓ | ✓ |
| `checkpoint` skill | ✓ | ✓ |
| Rule for pull requests from `agent/` and `copilot/` branches (`.claude/rules/unattended-agent-prs.md`: diffs only, never run on the owner's machine) | ✓ | ✓ |
| `handoff` skill (end a session into the repo, print a starting prompt) | ✓ | ✓ |
| `gc` skill and `gc.py` (remove worktrees and branches already in the default branch) | ✓ | ✓ |
| Decisions record (`docs/decisions.md` + theme files, status lines) | ✓ | ✓ |
| Workflow check (`.agent-workflow/check.py`) | ✓ | ✓ |
| `planner`, `architect` (Fable) and `executor` (Sonnet) agents | | ✓ |
| `parallel-work` skill | | ✓ |
| Plans (`docs/plans/` README, template, active-list check) | | ✓ |

Light suits small or rarely changed projects; full suits multi-session programmes.

**Managed** files (agents, skills, the rule, the hook, the check, the plan template) are the kit's:
`sync` updates them and never overwrites a local edit. When both the repository and the kit changed
a file, `sync` shows the diff; merge by hand and run `workflow-kit resolve <path>`. To opt out of a
managed file, delete it and run `workflow-kit exclude <path>`; for a hook, `sync --apply` then
removes the kit's wiring for it from `.claude/settings.json`, and reports any wiring the repository
wrote itself. **Seeded** files (`CLAUDE.md`, the decisions docs, `docs/plans/README.md`,
`.agent-workflow/config.json`) are written once and belong to the repository; `sync` never rewrites
or restores them.

## Where the kit's files live

The kit's own files are in `.agent-workflow/`: the lock, the config, the two hooks, `check.py`,
`gc.py`, `plant-break.py` and the review checklists. Each agent tool's folder holds only what that
tool must find there itself: `.claude/` for Claude Code, `.agents/` for Antigravity.

**Moving from the older layout.** Kits before this one kept their files in `.claude/`. The first
`workflow-kit sync --apply` with this kit moves them and rewires the hooks. It moves nothing while
an edited guard, Stop-checks script or `check.py` can't read the new config path, and shows the
diff to merge. An edited file stays at its old path and is reported until it is merged. Stubs at
`.claude/hooks/guard-default-branch.py`, `.claude/hooks/stop-checks.py` and
`.claude/workflow/check.py` keep old callers, such as a CI job, working. Sync lists every tracked
line that still names an old path (`OLD PATH`). Once those are fixed, `workflow-kit drop-stubs`
removes the stubs. Never `exclude` a stub: the workspace guard reads an excluded guard path as the
repository opting out of the guard.

**Tools.** The lock names the agent tools a repository uses: `init --tools claude,antigravity`, or
`sync --apply --add-tool antigravity` later. A lock that names none means Claude Code alone. With
Antigravity, `AGENTS.md` holds the instructions for every tool, and `CLAUDE.md` starts with
`@AGENTS.md`. `workflow-kit split-instructions --apply` moves an existing `CLAUDE.md`'s text across
once and lists the lines that concern Claude Code alone. Antigravity also gets the always-on rules
in `.agents/rules/` and copies of the skills in `.agents/skills/`. `check.py` keeps the two skill
copies identical, and it checks every file Antigravity loads against Antigravity's 24,000-byte cut.

**Agents.** Each agent has one source, `kit/roles/<name>.md`, with a neutral tier and access and
Claude Code's own fields. Claude Code gets `.claude/agents/<name>.md` and Antigravity gets
`.agents/agents/<name>.md`, with the same prompt. In Antigravity the tier picks the model (`pro`, or
`flash` for `explore`) and the access picks the tools, using only the tool names Antigravity's hooks
documentation gives: a name it doesn't know can hang a subagent. In both tools, an agent meant to be
read-only that holds the shell is read-only by instruction.

**Hooks in Antigravity.** The kit owns one group, `agent-workflow`, in `.agents/hooks.json`, and
keeps every other group there as it is. Its hooks run the same two scripts with
`--format antigravity`: the branch guard on edits, reads and shell commands, and the Stop checks'
baseline and Stop hook, each with a 180-second timeout. The command finds the checkout with
`git rev-parse --show-toplevel`, because Antigravity documents no project-folder variable. Sync
rewrites the kit's group to the current kit's, so put a repository's own hooks in a group of their
own. A kit group that also holds a hook the repository added is reported, not overwritten. The Stop
checks run only when a turn ends on its own, never after the user cancels or an error.

The deny baseline is the same list in both tools, with the same opt-out list. Claude Code enforces it
itself. In Antigravity the guard enforces it, refusing the commands and the reads of the secret files,
so it is weaker: Antigravity ignores a hook that crashes or exits non-zero, and then the call goes
ahead. In both tools, a read rule doesn't stop `cat .env` through the shell. An edit under
`.agent-workflow/` asks first in both tools (in Antigravity with `force_ask`, which ignores an
earlier "Always Allow"). In a run where no one can answer, such as a headless one,
the ask is refused.

The owner checked these facts in Antigravity on 2026-12-10.
- Hooks start in `.agents/`, and they run in headless runs (`agy -p`) and for subagents' calls.
- A hook's `deny` holds even under `--dangerously-skip-permissions`, which only overrides `ask` and
  `force_ask`.
- A subagent started with its own workspace (`branch` or `share`) works in a worktree under
  `~/.gemini/antigravity-cli/worktrees/`, on a branch of its own. Both that worktree's guard and the
  parent repository's guard run for each of its calls. The parent's copy judges only its own
  checkout, so it lets the worktree's edits through.
- A change to `.agents/hooks.json` reaches only sessions started after it. Start a new session after
  a sync.

The kit doesn't send `run_workflow`, which runs a script file, to the guard, because the guard
can't judge what a script will do. That is a known gap. To confirm the guard is alive in an Antigravity session, ask the agent to edit a
file while the checkout is on `main`: it must be refused.

**Claude Code only.** These work only in Claude Code: the desktop app's features, the user-level
workspace guard (`install-workspace-guard`), resuming an agent with `SendMessage`, and any user-level
Claude Code setting, deny rules included.

## Install the plugin (your machine)

In Claude Code:

```
/plugin marketplace add ryangswe/agent-workflow
/plugin install workflow@agent-workflow
```

If you added the marketplace before the rename, it is probably still listed as `claude-workflow`.
Remove it and add it again under the new name: run `/plugin marketplace remove claude-workflow`, then the two
commands above.

If the repository is private, git on that machine must already have access (`gh auth login` and
`gh auth setup-git`, or an SSH key). It is public today: keep anything private out of it. Auto-update is off for your own marketplaces by default:
turn it on in `/plugin` → Marketplaces, or run `/plugin marketplace update agent-workflow`.

Then, in any repository:

- `/workflow:init`: choose a level, copy the kit, fill in `CLAUDE.md`, wire the check into CI.
- `/workflow:sync`: update the managed files; `--level full` moves a light repo up.

## Without the plugin (cloud sessions, other machines)

Any Claude session with access to this repository can do the same by hand:

```
git clone --depth 1 https://github.com/ryangswe/agent-workflow /tmp/agent-workflow
python3 /tmp/agent-workflow/plugins/workflow/bin/workflow-kit init --level light --target .
```

then follow `plugins/workflow/skills/init/SKILL.md` from step 4 (fill in `CLAUDE.md`, wire the
check, commit). `status`, `sync [--apply] [--level full] [--add-tool TOOL]`, `resolve`, `exclude`,
`drop-stubs` and `split-instructions [--apply]` work the same way.

## What gets checked

`python3 .agent-workflow/check.py` (run it in CI or the test suite):

- `CLAUDE.md` stays under its byte budget (14 KB by default).
- Every skill has a matching `name:` and a description, and is named in `CLAUDE.md` or an agent.
- Every path-scoped rule in `.claude/rules/` has a strict `paths:` header naming real paths.
- The decisions index stays under budget and its lines parse; every theme file is named by a
  heading and every detail entry opens with a status line; every index line's date is backed by
  an entry marked `live, indexed` in its theme file, and every such entry by a line of its date.
  The match is by date, so several same-date lines can rest on one entry.
- Each decisions theme file stays under `decisions_theme_max_bytes` (40 KB for new repositories;
  off unless set). Entries that no longer apply move to `docs/decisions/archive/`, which is not
  loaded or checked.
- The plans' active list agrees with each plan's `Status:` line.
- `stop_checks`, if set, is a list of checks with a name, a command and a timeout, adding up to no
  more than 60 seconds each and 120 in all.
- `python3 .agent-workflow/check.py --trust-checkout [--pr N]` (used by `/checkpoint`, `reviewer`
  and `plant-break.py`) verifies that a checkout and its unmerged commits do not come from an
  unattended `agent/` or `copilot/` branch.

Budgets, the branch guard's exempt folders and the Stop checks live in
`.agent-workflow/config.json`.

## Stop checks

When a session stops after changing the repository, `.agent-workflow/hooks/stop-checks.py` runs a
few quick checks. It holds the session only when a check that passed earlier in the same session now
fails, and then only once for each break. A check that was already failing when the session began to
edit produces a notice and never holds anyone. The hook does nothing until
`.agent-workflow/config.json` lists the checks:

```json
"stop_checks": [
  {"name": "tests", "command": "python3 -m unittest", "timeout_seconds": 60}
]
```

The checks first run at the session's first edit, before it lands, and the result is the session's
baseline. They must be a fixed set (not "the tests for the changed files"), write no file git can
see, and be safe to run while another copy of them runs in the same checkout. Each gets at most 60
seconds, and all of them together at most 120. The hook needs a POSIX system and does nothing elsewhere.

The branch guard is a backstop for an agent that means to follow `CLAUDE.md`, not a security
boundary: it parses simple shell commands and fails open. Protect the default branch on the
remote too (GitHub branch protection or a ruleset: no direct pushes, required checks).

The guard runs only in sessions that load the repository's own settings, which are sessions
started in the repository. A session started in a parent folder, or in another repository, isn't
guarded there. `workflow-kit install-workspace-guard` closes that gap on one machine. It copies the
guard to `~/.claude/hooks/guard-kit-repos.py` and wires it in `~/.claude/settings.json` with
`--workspace`, which makes it find each call's repository from the call itself. It then guards
every repository that carries the kit and wires the guard, and passes everything else. The command
backs up the settings file and prints only the entry it adds. `check-workspace-guard` reports
whether the guard is wired, present and current. Run `install-workspace-guard` again after a kit
update to refresh the copy.

`init` and `sync --apply` also add a small deny list to `.claude/settings.json`: `git push --force`
/ `-f`, `sudo`, and reading `.env`, `.env.local`, `.env.*.local` and `.env.production`. Use
`--force-with-lease` to update your own feature branch after a rebase. The env rules name the files
that hold real values rather than `.env.*`, which would also hide tracked templates such as
`.env.example` that agents edit; add any other secret-holding name your repository uses. Deny rules
win over any allow at any scope, so the list stays short. Sync adds missing rules and removes only
rules an earlier kit added and has since withdrawn (`Read(**/.env.*)`), saying so in its output. To
drop one, delete it from `settings.json` and list it under `"permissions_deny_opt_out"` in
`.agent-workflow/config.json`, or sync will put it back. The same list drops the rule in
Antigravity.

The kit leaves Claude Code's bash sandbox off, because it can break SSH remotes, local dev
servers and GPU tools. Turn it on per repository with `/sandbox` once you've checked that the
repository's commands still work under it.

## Public repositories

Everything the kit writes is committed. For a public repository, decide first whether internal
process notes may be published; `/workflow:init` asks.

## Credits

The `handoff` skill adapts Matt Pocock's `handoff` (github.com/mattpocock/skills, MIT): point at
existing artifacts instead of copying them, name the skills to load, redact secrets. It differs in
writing state into the repository instead of a temp file, so it survives cloud sandboxes and
reaches other machines.

## Developing the kit

- `python3 -m unittest discover -s tests` runs the tests (standard library only).
- `claude plugin validate .` and `claude plugin validate ./plugins/workflow` check the manifests.
- The plugin has no `version`, so installs track the latest commit.

## Measuring the reviewer

`tools/review-eval/` replays PRs that introduced bugs a later commit fixed, in a snapshot with no
later history, and counts whether a reviewer config flags each bug's lines. It is not synced into
repositories; it runs where the target checkout is. See its README.
