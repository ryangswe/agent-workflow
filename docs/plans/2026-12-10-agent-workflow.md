# agent-workflow: the kit for Antigravity as well as Claude Code

- **Date:** 2026-12-10 (draft 6: the owner's choices applied, two fresh reviews of the folder move,
  and the Agentic workflow lead's review)
- **Status:** Done (approved by the owner on 2026-12-10, draft 6, with the deny baseline on by
  default in Antigravity)
- **Branches:** one per pull request, starting with `agent-workflow-rename` (pull request 1)
- **Source:** the owner's request of 2026-12-10 to make the kit usable by agent tools other than
  Claude Code, and their answers to draft 3's choices on the same day.
- **Owner time, total:** about 70 minutes. That covers two reinstalls of the
  workspace guard, the live check in Antigravity (T11), and the local folder move (T2).

## Goal

The kit becomes **agent-workflow**. It writes the same workflow for Claude Code and for Google's
Antigravity CLI (`agy`), alone or together, and its own files stop depending on Claude Code. Each
repository says which tools it uses. From one source, the kit writes a shared instructions file,
the skills, the agents, the always-on rule and the hooks for each of them. The kit's scripts,
configuration and lock live in a folder that belongs to no agent tool, `.agent-workflow/`.

After this work, a session in Antigravity follows the same plans, decisions, handoffs, checkpoint,
branch guard and review rules as a Claude Code session. It can pick up a handoff that a Claude Code
session wrote, and the other way round. A repository worked only in Antigravity has no `.claude/`
folder and no `CLAUDE.md`.

This plan does not build the following.

- **Codex support.** The owner decided against it on 2026-12-10. The design leaves room for another
  tool, and the Codex facts gathered for draft 3 are in this file's git history.
- One session that hands tasks to workers from another vendor.
- A skill that asks another model family for a review.
- A user-level guard for Antigravity, the equivalent of `install-workspace-guard`. It changes the
  user's machine, so it is a later step.

## Decided by the owner on 2026-12-10

1. Codex is not integrated.
2. The repository and the project are renamed to `agent-workflow`, in place.
3. The kit's own files leave `.claude/`, so the kit works with tools other than Claude Code. Only
   the files that a tool itself must find stay in that tool's folder.
4. The deny baseline applies in Antigravity by default, with the same per-project opt-out as in
   Claude Code (see "The deny baseline in Antigravity").
5. The owner runs the live check (T11).
6. No session runs `agy`. The owner wants to stay clear of any use that could break Antigravity's
   or Gemini's terms, so they do the Antigravity part themselves, in Antigravity with Gemini. T1
   is therefore the owner's, and the pre-run report is withdrawn. The owner then chose that this
   session writes pull request 4's files from Antigravity's documentation, without running
   anything, and that the owner tests them in Antigravity. Facts marked **(T1)** are taken from
   the documentation and checked in the owner's tests (T11). Where the documentation is silent,
   the files take the safer reading and the README says so.

The session that drafted this plan builds it. The Agentic workflow lead may take over the kit's
maintenance later.

## The pull requests, and what each changes for the seven existing repositories

Every repository today names only Claude Code.

- **Pull request 1 (T2)** renames the repository. Nothing changes in the repositories, because
  GitHub redirects the old name and none of their settings names the marketplace.
- **Pull request 2 (T3, T4)** makes every kit script read both the old and the new layout, and
  rewords the managed text so it names "the instructions file" rather than `CLAUDE.md`. Nothing
  moves yet. After it merges, the owner reinstalls the workspace guard, which can then recognise a
  kit repository in either layout. This ordering means no repository can lose the guard partway
  through the move.
- **Pull request 3 (T5 to T7)** moves the kit's own files to `.agent-workflow/` on each repository's
  next `sync`, and adds the tools and the instructions, rule and skill handling. Stubs at the old
  script paths keep every running session and CI job working. Each repository then has to:
  - change one CI line, which `sync` prints;
  - update its own files that still name old paths, which `sync` also lists.
- **Pull request 4 (T8 to T11)** regenerates the five agent files from the new role sources, and a
  test pins them byte-identical to the files after pull request 3. It changes both hook scripts,
  with their behaviour in Claude Code unchanged. The owner reinstalls the workspace guard again.

No repository gets an Antigravity file until it runs `sync --add-tool antigravity`.

## What exists today

- `workflow-kit` copies files from `kit/files/` (managed) and `kit/seeds/` (seeded) into a
  repository, by level. `sync` never rewrites a seed and writes seeds only on a level upgrade.
  Every command reads a file's bytes through `source(entry)`, so each manifest entry is one kit
  file.
- The lock's `files` and `excluded` lists are keyed by path. `merge_settings()` wires the hooks and
  the deny rules into `.claude/settings.json`. It rewrites the guard's command only when it matches
  one of `OLD_GUARD_COMMANDS` exactly. The Stop checks' two commands have no such list, so a changed
  one only gets a `REVIEW` note, and `REVIEW` notes don't change `sync`'s exit code.
- Every wired hook command starts with `[ -f <script> ] || exit 0`, so a hook whose script is
  missing passes silently.
- The kit's own files are all under `.claude/`:
  - the seeded config, `.claude/workflow.json`;
  - the lock, `.claude/workflow.lock.json`;
  - `check.py` and `gc.py`, in `.claude/workflow/`;
  - the two hooks, in `.claude/hooks/`;
  - `.claude/review-checklists.md`;
  - the always-on rule, `.claude/rules/unattended-agent-prs.md`.
- The guard (`_exempt_dirs`), the Stop checks (`load_checks`) and `check.py` (its config loader)
  each hard-code `.claude/workflow.json`. `cmd_check` hard-codes `.claude/workflow/check.py`.
  `check.py` fails when there is no `CLAUDE.md`. Both hooks find their repository three folders up
  from their own path.
- The user-level workspace guard is a copy of the branch guard. It recognises a kit repository only
  by `.claude/workflow.lock.json`, and passes everything else.
- Outside this repository, the old paths are also named by:
  - the seven repositories' CI files, which call `python3 .claude/workflow/check.py`;
  - the owner's monthly baseline report.
- Seeded files, such as each repository's `CLAUDE.md`, `docs/decisions.md` and
  `docs/plans/README.md`, name the old paths too. So may a repository's own allow rules and its
  `stop_checks` commands.
- Both `CLAUDE.md` seeds load the decisions index with a Claude Code import,
  `@docs/decisions.md`. The index has its own 20,000-byte budget, apart from `CLAUDE.md`'s 14,336
  bytes.
- The agents meant to be read-only in Claude Code (reviewer, planner, architect, Explore) hold
  `Bash`, so they are read-only by instruction.
- The kit is standard-library Python 3.9 with no YAML parser. `check.py` has a small frontmatter
  reader.

## Antigravity's contract this plan relies on

This was read on 2026-12-10 from antigravity.google/docs (customization discovery, rules, skills,
subagents, hooks, the headless CLI and the Claude Code migration page), with code.claude.com/docs
for the Claude Code side. A second reader re-checked the claims the plan rests on. Nothing has been
run yet. T1 checks the points marked **(T1)** on a real machine.

### Instructions and rules

- Antigravity reads `AGENTS.md` and `GEMINI.md` in the workspace folder and each parent up to the
  repository root, and it reads `.agents/rules/*.md`. A rule file needs `trigger: always_on` in its
  frontmatter to load every time.
- Each file is cut at 24,000 bytes, counted after `@[label](path)` includes are expanded. All
  always-on rules share a 20,000-token budget with the user's global rules. Over the budget, the
  largest files become pointers. `@path` without a label does not include a file.
- Claude Code v2.1.277 and later reads `AGENTS.md` itself, but by default only when there is no
  `CLAUDE.md`. A `CLAUDE.md` holding `@AGENTS.md` imports it in every session. Imports nest up to
  four hops, so `@docs/decisions.md` inside `AGENTS.md` still loads in Claude Code.

### Skills and agents

- Both tools use `SKILL.md` with `name` and `description`. Antigravity reads
  `.agents/skills/<name>/SKILL.md`, and Claude Code reads only `.claude/skills/<name>/SKILL.md`.
  Antigravity's `name` must match the folder.
- Antigravity reads agents from `.agents/agents/<name>.md`. The frontmatter has `name`,
  `description`, an optional `tools` allowlist, `model` (`inherit`, `pro` or `flash`), and
  `mainAgent` and `subagent`. The body is the system prompt. The main agent may start subagents on
  its own, several at once. A misspelled tool name may hang a subagent **(T1: every tool name,
  including the search, list and web tools)**.

### Hooks

| | Claude Code | Antigravity |
|---|---|---|
| File | `.claude/settings.json` | `.agents/hooks.json`, a map of named hook groups |
| Shell tool and command | `Bash`, `tool_input.command` | `run_command`, `toolCall.args.CommandLine` |
| Edit tools and path | `Edit`/`Write`/`NotebookEdit`, `tool_input.file_path` | `write_file` and `edit_file`, `toolCall.args.Path` **(T1: any others; is `Path` absolute?)** |
| Block | exit 2, reason on stderr | JSON on stdout with a required `decision`: `{"decision": "deny", "reason": …}` |
| Ask the user | not used by the kit | `{"decision": "ask", …}` |
| Keep working at Stop | exit 2 | `{"decision": "continue", "reason": …}` |
| Loop flag at Stop | `stop_hook_active` | `continuationActive` |
| Session id | `session_id` | `conversationId` |
| Payload's folder | `cwd` | `cwd`, which the docs say is not the hook process's own folder, and `workspacePaths` |
| Default timeout | 600 s | 30 s, no documented maximum |

Antigravity doesn't document these points **(T1)**:

- what a crashed or timed-out hook does;
- what exit 0 with empty stdout means;
- which folder a hook process starts in;
- whether its permission settings include a project-level deny list. Its hook output has a
  `permissionOverrides` field, so it has permission settings of some kind.

## Approach

- **Rejected:** using an existing generator instead of writing renderers. rulesync, Ruler and
  agentsync were compared on 2026-12-10.
  - Ruler and agentsync have no hooks, and their Antigravity support is missing or out of date.
  - rulesync covers Antigravity fully, but it doesn't fit:
    - it is a Node tool that target repositories can't run;
    - it only renames hook events and copies their config, so each hook script would still get
      Antigravity's own input;
    - it put out three major versions in the three days before 2026-12-10.

  rulesync's event and field tables are a useful cross-check for T8 and T9.

### 1. The kit's own folder

The kit's own files move to `.agent-workflow/` in every repository.

| Today | After |
|---|---|
| `.claude/workflow.json` (seeded) | `.agent-workflow/config.json` |
| `.claude/workflow.lock.json` | `.agent-workflow/lock.json` |
| `.claude/workflow/check.py`, `gc.py` | `.agent-workflow/check.py`, `gc.py` |
| `.claude/hooks/guard-default-branch.py`, `stop-checks.py` | `.agent-workflow/hooks/…` |
| `.claude/review-checklists.md` | `.agent-workflow/review-checklists.md` |

The always-on rule's source becomes `.agent-workflow/rules/unattended-agent-prs.md`. Each tool finds
rules only in its own folder, so the kit copies the rule to `.claude/rules/` for Claude Code and to
`.agents/rules/` (with `trigger: always_on`) for Antigravity.

A tool's folder keeps only what that tool itself must find.

- **Claude Code:** `CLAUDE.md`, `.claude/skills/`, `.claude/agents/`, `.claude/rules/` and
  `.claude/settings.json`.
- **Antigravity:** `AGENTS.md`, `.agents/skills/`, `.agents/agents/`, `.agents/rules/` and
  `.agents/hooks.json`.

Claude Code's worktrees stay in `.claude/worktrees/`, where Claude Code makes them. The guard and
`gc.py` keep knowing that folder, and learn Antigravity's if T1 finds that it uses one.

- **Rejected:** `.agents/` for the kit's own files. Antigravity treats that folder as its own
  configuration, and the kit's scripts aren't Antigravity configuration.

#### First, every script reads both layouts (pull request 2)

Before anything moves, every script learns to find the new paths and to fall back to the old ones.

- **The branch guard, the Stop checks and `check.py`** read the config from
  `.agent-workflow/config.json`, falling back to `.claude/workflow.json`.
- **The workspace guard** recognises a kit repository by either lock, and checks exclusion under
  either path.
- **`workflow-kit`** reads the lock from either path, and `cmd_check` runs whichever `check.py`
  exists.

The owner then reinstalls the workspace guard. From then on, a repository can be in either layout
without losing a guard or a check.

The branch guard finds its repository from its own location, three folders up. That holds at both
the old and the new path. So its bytes don't change again when it moves in pull request 3, and a
test pins that. The workspace guard copy installed after pull request 2 therefore stays current
through the move. Only pull request 4 changes the guard again.

#### Then the move (pull request 3)

The first `sync` with the new kit moves a repository's files as follows.

- **The lock.** It reads the old lock and translates every key in `files` and `excluded` to the new
  path, so an excluded hook stays excluded and isn't wired again.
- **The opt-outs.** It reads `permissions_deny_opt_out` from whichever config exists, before
  merging the deny rules, so opted-out rules don't come back. That also holds in a dry run.
- **No move while a script is edited.** The four scripts that read the config (the guard, the Stop
  checks, `check.py` and `gc.py`) must match pull request 2's kit before anything moves. If one is
  edited, `sync --apply` moves nothing, exits non-zero and says which script to merge. An edited
  copy made before pull request 2 can't read the new config path, so moving the config past it
  would switch it to default settings without a word.
- **Unedited managed files** move to their new paths.
- **An edited checklist or rule is not moved.** `sync` writes the kit's version at the new path,
  leaves the edited one where it is, and reports both, with a diff, as "changed in both". The user
  merges the edit into the new file, deletes the old one, and runs `resolve` on the new path.
- **The seeded config** moves as it is. That is a one-time exception to the rule that `sync` never
  touches seeds. If both paths already exist, `sync` keeps the new one and reports the old one.
- **The hook wiring.** `merge_settings()` gets old-command lists for all three wired commands: the
  guard, the Stop checks' baseline and the Stop hook. It rewrites each old command to the new
  path. A hook command it can't recognise gets a `REVIEW` note, and from now on a `REVIEW` note
  about a hook makes `sync --apply` exit non-zero.
- **Stubs at the three old script paths.** `.claude/workflow/check.py`,
  `.claude/hooks/guard-default-branch.py` and `.claude/hooks/stop-checks.py` become managed stubs.
  Each finds the new script from its own location, passes on its arguments and stdin, and exits
  with that script's exit code. A session that started before the move, a customised hook command
  and a CI job that still calls the old path all keep working. The stubs are written only into
  repositories whose lock had the old paths, never into new ones. Each stub's own lock entry is
  marked `legacy`, so later syncs keep it without needing the old lock.
- **Old paths in the repository's own files.** `sync` lists every tracked line that still names an
  old path. That covers the CI files, the seeded files (`CLAUDE.md`, `docs/decisions.md`,
  `docs/decisions/process.md` and `docs/plans/README.md`), allow rules and `stop_checks` commands.
  Each repository's sync ask lists the same lines. A repository keeps the stubs until all of them
  are fixed. Once it has excluded the stubs, `check.py` fails on any old path left in its
  instruction files and config.
- **Edits to the kit's folder still need permission.** Claude Code asks before an agent edits a
  file in `.claude/`. The config in `.agent-workflow/` holds `stop_checks`, which are shell
  commands the Stop hook runs. To keep the same protection, `merge_settings()` adds `ask` rules
  for edits under `.agent-workflow/`, and the Antigravity guard answers `ask` for those paths. T1
  confirms the `.claude/` behaviour this copies.

A later kit release stops writing the stubs, once all seven repositories have moved and excluded
them.

### 2. Each repository names its tools

The lock gains `"tools"`. A missing field means `["claude"]`, so existing repositories stay as they
are. The list can be `["claude"]`, `["antigravity"]` or both. `init --tools …` and
`sync --add-tool <tool>` set it, and `status` shows it. Removing a tool is left for later, because
`sync` never deletes files today, and removing a tool would also have to unwire its hooks.

The engine changes in four ways.

- A manifest entry gains a `tools` list beside `levels`, and is written when the repository names
  any of them.
- An entry may name a `render` function in place of a `source` file. Every command reads an entry's
  bytes through one `entry_bytes(entry, tools)` function. It replaces the direct
  `source(entry).read_bytes()` calls in `init`, `classify`, `sync` and `resolve`.
- An entry may be marked `legacy`, which writes it only where the lock had the old paths. The stubs
  use this.
- A seed entry may name a `variant`, chosen by the tools.
  - `claude-only` is today's `CLAUDE.md`.
  - `shared` is `AGENTS.md` plus a short `CLAUDE.md`.
  - `antigravity-only` is `AGENTS.md` alone.

  `--add-tool` writes the new variant's missing seeds, as a level upgrade does, and never
  overwrites one. It skips the instruction seeds when `CLAUDE.md` already exists, because
  `split-instructions` makes those from the repository's own text.

### 3. One instructions file, and the decisions index in each tool

When a repository names Antigravity, `AGENTS.md` holds the instructions. With Claude Code as well,
`CLAUDE.md` becomes a short file whose first line is `@AGENTS.md`. It keeps only what concerns
Claude Code alone, such as which agent runs on which model.

`sync --add-tool` doesn't move any text. It prints the steps. `workflow-kit split-instructions
--apply` does the move once.

- It renames `CLAUDE.md` to `AGENTS.md` and writes the short `CLAUDE.md`.
- It lists the lines that name Claude Code, its models or its commands, for the user to move back
  by hand.
- It refuses when `AGENTS.md` already exists, and says how to merge the two files by hand.

The decisions index loads in Claude Code through the `@docs/decisions.md` line, which is now in
`AGENTS.md`. In Antigravity it loads through a managed rule, `.agents/rules/workflow-decisions.md`,
with `trigger: always_on` and `@[decisions index](../../docs/decisions.md)`. That is a separate
file, so the 24,000-byte cut applies to the index alone. The index's own 20,000-byte budget already
keeps it under the cut.

`check.py` reads the tools from the lock (a missing lock or field means `["claude"]`) and gains
these rules.

- `CLAUDE.md` is required only when Claude Code is named.
- With Antigravity named, `AGENTS.md` must exist and stay under 24,000 bytes after its includes are
  expanded. Each always-on rule must too.
- With both tools named, `CLAUDE.md` must start with `@AGENTS.md`, and the two files together must
  stay within the existing 14,336-byte budget. A Claude-only repository with an unrelated
  `AGENTS.md` is not affected.
- A skill counts as named when either file names it.
- `check_rules` accepts a `trigger: always_on` header.

Between `--add-tool` and the split, `check.py` fails on the missing `@AGENTS.md` line. `sync` warns
about that ahead of time.

### 4. Skills in each tool's folder, kept identical

Each skill is written to `.claude/skills/` when Claude Code is named and to `.agents/skills/` when
Antigravity is. Both copies are managed. `argument-hint` is dropped from `handoff`, where it only
shows a hint in Claude Code's menu, so the two copies are byte-identical. `check.py` fails when they
differ. A repository that edits a kit skill on purpose has to edit both copies, and the failure
message says so.

- **Rejected:** symlinks between the two folders. They break on Windows checkouts and in some
  upload paths, and the kit's hash logic assumes regular files.

### 5. Agents from a neutral source

Each kit agent gets one source file, `kit/roles/<name>.md`. Its frontmatter is a fixed, flat format
that the kit's own reader parses:

- `name` and `description`;
- `tier`: `frontier`, `strong` or `fast`;
- `access`: `read-only` or `edit`;
- each of Claude Code's own fields, with a `claude.` prefix and in today's order.

The body is the agent's prompt.

- **Claude Code** gets `.claude/agents/<name>.md`, byte-identical to the files after pull
  request 3, including the `Explore` agent's capitalised name.
- **Antigravity** gets `.agents/agents/<name>.md`, with `subagent: true` and `mainAgent: false`.
  - The tier sets `model`: `frontier` and `strong` give `pro`, and `fast` gives `flash`.
  - The access sets `tools` from the names T1 recorded. `read-only` gets the read, search, list
    and web tools plus `run_command`, and `edit` adds the write tools. Antigravity's own Claude Code
    importer uses the same mapping.

In both tools, a read-only agent that holds a shell is read-only by instruction. The README says
this once.

### 6. Hooks: one core, an adapter for each tool

The two hook scripts keep their logic and gain `--format claude|antigravity`, with `claude` as the
default. An adapter turns each tool's input into the facts the logic uses: shell or edit, the
command, the file path, the session id and the loop flag. It then turns the decision back into that
tool's answer.

For Antigravity, the hooks answer as follows.

- The guard prints `{"decision": "deny", "reason": …}`, `{"decision": "ask", …}` or
  `{"decision": "allow"}` on stdout, always with a `decision`, and exits 0.
- The Stop check prints `{"decision": "continue", …}` to hold the session, or the "let it stop"
  answer that T1 records. It reads `continuationActive`.
- Notices go to stderr, never to stdout.
- The scripts keep finding their repository from their own location, as they do today. The
  payload's `cwd` only resolves relative commands and paths.

`merge_settings()` gets a sibling that writes the kit's entries into `.agents/hooks.json` as one
hook group named `agent-workflow`. It keeps the repository's own groups, and it follows the same
rules on exclusion and `REVIEW` notes. The baseline hook and the Stop hook both get an explicit
timeout of 180 seconds, above the Stop checks' own 120-second ceiling, so Antigravity's 30-second
default never applies.

How the command finds the script depends on the folder T1 finds a hook process starts in. If it is
anywhere inside the repository, a subfolder included, the command finds the root with
`git rev-parse --show-toplevel`. If it can be outside, T1 escalates, because a guard that can't find
its script exits 0 and protects nothing.

### 7. What stays Claude Code only

The README and `docs/workflow.md` say this plainly. These work only in Claude Code:

- the desktop app's features;
- the user-level workspace guard;
- resuming an agent with `SendMessage`;
- the deny baseline's enforcement inside the tool itself. In Antigravity a hook enforces it, and a
  hook can fail open;
- any user-level Claude Code setting, deny rules included. None of them applies to an Antigravity
  session.

### 8. What goes in this public repository's log

The execution log is public. It records commands, results and short summaries, with home folders
and any other repository's names and contents removed. These stay outside this repository, in the
owner's private records:

- dry-run output from real repositories;
- the list of the owner's own tools that name the old paths or the old repository name.

## Risks and open questions

- **The guard can fail open in Antigravity.** If a hook crashes, times out or can't find its
  script, the tool may run anyway. The kit already treats the guard as a backstop, not a security
  boundary. T1 finds out what each failure does, and T11 checks that the guard is alive in real
  sessions. The README tells users how to confirm it.
- **The move touches all seven repositories.** Each needs one CI line and its own old-path mentions
  changed. The stubs keep it working until then. The moves go out as one `sync` ask per repository
  to its lead, in the usual way. They replace any older sync ask still open for that repository.
  They go out only after three things: the owner has reinstalled the workspace guard, the owner's
  own tools that read the kit's layout are ready for it, and the Agentic workflow lead has
  confirmed both.
- **The workspace guard can be out of date.** It is a copy that only the owner can reinstall.
  Pull request 2 makes it read both layouts before anything moves. From pull request 2 on,
  `sync --apply` finishes its writes and then runs the existing out-of-date check. While the
  installed copy differs from the kit's guard, it exits non-zero, with a message that names the
  kit commit the copy should match. The owner reinstalls only from merged kit commits, never from a
  branch.
- **A wrong Antigravity tool name hangs a subagent.** T1 records every tool name, and a test pins
  the renderer to that list.
- **Antigravity's shared rules budget.** At their byte budgets, the index, the instructions and the
  safety rule together use up to about 10,000 of the 20,000 tokens, which the user's global rules
  also draw on. Over the budget, the largest file, most likely the index, becomes a pointer. The
  README says so.
- **Two copies of every skill** in a repository that names both tools. They can't drift without
  `check.py` failing. The cost is about 16 KB of repeated text.
- **The old repository name.** GitHub's redirect works only while no new repository takes the old
  name, so the old name is never reused.

### The deny baseline in Antigravity

The owner chose, on 2026-12-10, to apply the deny baseline in Antigravity as well. It covers
force-pushes, `sudo` and reading the files that hold real secrets (`.env`, `.env.local`,
`.env.*.local` and `.env.production`).

In Claude Code it already works per project. Every repository gets the rules by default and drops
any of them by listing it under `permissions_deny_opt_out` in its config.

In Antigravity it works the same way.

- A repository that names Antigravity gets the same rules by default, and drops them with the same
  opt-out list. That keeps one policy for both tools, so a secret file is protected the same way
  whichever tool opens it.
- If T1 finds a project-level deny list in Antigravity's own permission settings, the rules go
  there. If not, the guard's Antigravity format refuses those commands, and T9 also hooks
  Antigravity's file-read tools, so a `.env` file can't be read through them.
- The Antigravity version is weaker. Claude Code enforces its deny list itself, while a hook can
  fail open. The README says so. It also says that in both tools a read rule doesn't stop
  `cat .env` through the shell.
- The cost is a small part of T9.

## Tasks

### T1 — Check Antigravity's contract on a real machine

- **Status:** Complete: the owner checked the **(T1)** facts in Antigravity on 2026-12-10, as part
  of T11 (decision 6: no session runs `agy`)
- **Depends on:** the owner's OK on the pre-run report below
- **Before any run:** `agy` runs on the owner's machine with their own sign-in, and a run isn't
  confined to its folder. So no session runs `agy` until the owner has read and approved a pre-run
  report. The report is built from settings files and documentation. Before it uses `agy --help`, it
  checks in the documentation that the command starts no probe or sign-in. It is one check for
  every use of `agy` on that machine. The report and its details stay in the owner's private
  records, and the public log says only when the owner approved it. Each point is recorded with the
  setting or command that shows it:
  - which folders an `agy -p` run can read and write outside its working folder, and whether it can
    run commands without asking;
  - which extensions and MCP servers load in a headless run, and whether they can be turned off
    for it;
  - the account's activity setting, and whether prompts and code are kept or used for training;
  - that the run uses the existing subscription sign-in, with no API key and nothing billed per
    use;
  - that runs of the kit's review tool with `--skip-probe`, whose isolation is unproven, are limited by
    the points above.

  The owner may also choose to run the commands below themselves.
- **Objective:** Once the owner has approved, run `agy` in a throwaway public repository with a
  minimal hook, skill, rule and agent. Record every fact marked **(T1)** above. That covers:
  - the folder a hook process starts in, including for a session started in a subfolder;
  - what a crash, a non-zero exit, a timeout, and exit 0 with empty stdout each do;
  - whether a 180-second `timeout` is honoured;
  - the Stop hook's "let it stop" answer;
  - every tool name, which of them read files and which write, and whether `Path` is absolute;
  - whether hooks run in headless runs (`agy -p`) and for subagents' tool calls;
  - whether a `trigger: always_on` rule and an `@[label](path)` include load;
  - where Antigravity puts worktrees, if anywhere;
  - whether there is a project-level permission deny list;
  - what a hook's `ask` answer does in a headless `agy -p` run.

  In Claude Code, it also records whether an edit in `.claude/` asks first, in which permission
  modes, and what an `ask` rule does in a headless (`claude -p`) session. The README says what
  `ask` does in unattended runs of both tools.
- **Success criteria:**
  - Each fact is recorded in the plan's log, with the command that showed it.
- **Verification:**
  - The log names each check and its observed result.
- **Escalate if:** a hook process can start outside the repository, hooks don't run headless or for
  subagents, or the run needs anything beyond the user's existing sign-in.

### T2 — Rename the repository to `agent-workflow` (pull request 1)

- **Status:** Complete
- **Depends on:** None
- **Objective:** Rename the repository after checking that the name is free on GitHub, then update
  what the rename doesn't carry.
  - **In this repository:**
    - the marketplace `name` in `.claude-plugin/marketplace.json`;
    - the title and install lines in `README.md`;
    - `CLAUDE.md`'s title and `docs/workflow.md`;
    - the marketplace and plugin descriptions that say "for Claude Code";
    - the seed link in `docs/decisions/process.md`, which reaches new repositories only.
  - **Kept:** the plugin's name, `workflow`, so `/workflow:init` stays.
  - **For existing users:** the README gets a remove-and-re-add step for anyone who installed the
    marketplace under the old name.
  - **Outside this repository:** the owner's tools that name the repository, listed in the owner's
    private records.
  - **The local folder:** move it after pull request 4, when no session or worktree is using it,
    then run `git worktree repair`. Tell the Agentic workflow lead before the move, because it
    sometimes works from that folder.
- **Success criteria:**
  - `git fetch` works in an existing clone that still uses the old address.
  - Adding the new marketplace and installing `workflow` works.
  - `sync` from the renamed checkout works in one kit repository.
- **Verification:**
  - The three steps above, recorded in the log

### T3 — Make the kit's text tool-neutral

- **Status:** Complete
- **Depends on:** None
- **Objective:**
  - In the managed skills, agents and checklists, replace "CLAUDE.md" with "the instructions
    file".
  - Move model names out of the role text.
  - Reword the other Claude Code mechanics in shared text, such as `SendMessage` in the architect's
    description and the `/checkpoint` slash form.
  - Drop `argument-hint` from `handoff`.
  - Delete `tools/review-eval/configs/C-codex.json`, since Codex is out.
- **Success criteria:**
  - `grep -n -E "CLAUDE\.md|SendMessage|/checkpoint"` over `kit/files/` finds only places where the
    Claude Code thing itself is meant.
  - The tests pass, updated where they pin the old text.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T4 — Read both layouts

- **Status:** Complete
- **Depends on:** None
- **Objective:** Make the branch guard, the Stop checks, `check.py`, `workflow-kit` and the
  workspace guard read the new config and lock paths, with a fallback to the old ones, as §1 says.
  Fix the hard-coded paths in `cmd_check` and in the workspace guard's exclusion check.
- **Success criteria:**
  - Each script behaves the same in a repository with the old layout and in one with the new
    layout.
  - From now on, `sync --apply` exits non-zero after its writes while an installed workspace guard
    differs from the kit's, and names the kit commit it should match.
  - The workspace guard guards a repository in either layout, and passes one that excludes it in
    either.
- **Verification:**
  - `python3 -m unittest discover -s tests`
  - The owner reinstalls the workspace guard after the merge, and `check-workspace-guard` reports
    it current.

T3 and T4 are pull request 2.

### T5 — The move

- **Status:** Complete
- **Depends on:** T4 merged and the workspace guard reinstalled
- **Objective:**
  - Move the kit's own files to their new paths in `kit/` and in the manifest.
  - Update every path in the scripts, skills, seeds, README and tests, and in the three review-eval
    configs that point at the reviewer and the checklists (`A-nochecklists`, `A-opus`, `B-sonnet`).
  - In `sync`, write the lock translation, the opt-out reading, the handling of edited files, the
    seeded config move, the old-command lists for all three hook commands, the non-zero exit on a
    hook `REVIEW`, the `legacy` stubs, the old-path listing, and the `ask` rules for edits under
    `.agent-workflow/`.
  - Point `install-workspace-guard` at the guard's new path in the kit.
- **Success criteria:**
  - A test repository made by today's kit syncs to the new layout. Its own setup includes:
    - one edited hook script;
    - an excluded Stop check;
    - a non-empty `permissions_deny_opt_out`;
    - a customised guard command;
    - a CI file and a `CLAUDE.md` that name the old paths.
  - After that sync:
    - the edited script is kept, reported, and not wired;
    - the excluded hook stays unwired;
    - the opted-out rules stay out;
    - the customised command gets a `REVIEW` note and a non-zero exit;
    - all three standard hook commands are rewired;
    - the old paths in the CI file and in `CLAUDE.md` are listed.
  - Each stub passes on its arguments and stdin and returns the new script's exit code. A failing
    check stays failing through the stub.
  - A repository made by the new kit gets no stubs.
  - A second `sync --apply` changes nothing.
  - Both hooks still find their repository from `.agent-workflow/hooks/`.
  - The guard's bytes are the same as in pull request 2, so `check-workspace-guard` still reports
    the copy installed after pull request 2 as current.
  - A repository with an edited hook script or `check.py` moves nothing and exits non-zero, naming
    the script.
- **Verification:**
  - `python3 -m unittest discover -s tests`
  - A dry run on a copy of one real kit repository, summarised in the log

### T6 — Tools in the lock and the sync engine

The field names are final: the lock's `tools`, and the manifest's `tools`, `render`, `legacy` and
`variant`. The owner's baseline report depends on them.

- **Status:** Complete
- **Depends on:** T5
- **Objective:**
  - Add `tools` to the lock and the manifest, with `entry_bytes()`, `render` entries and seed
    `variant`s.
  - Add `--tools`, `--add-tool` and the `status` line.
  - Update the tests that assume every kit file is under `files/` or `seeds/`
    (`tests/test_kit.py`, around lines 967 and 1007).
  - Update the plugin's `init` and `sync` skills to ask about the tools and pass them.
- **Success criteria:**
  - A lock with no `tools` field syncs to the same files as before T6.
  - `--add-tool antigravity` adds only Antigravity's files and the missing seeds. It leaves the
    instruction seeds alone when `CLAUDE.md` exists.
  - `init --tools antigravity` writes no `.claude/` file and no `CLAUDE.md`.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T7 — Instructions, rules and skill copies

- **Status:** Complete
- **Depends on:** T6, and Antigravity's documentation (decision 6)
- **Objective:** Add the seed variants, `split-instructions`, the decisions-index rule, the copies
  of the always-on rule, the `.agents/skills/` copies and the new `check.py` rules.
- **Success criteria:**
  - On a copy of a kit repository's `CLAUDE.md`, `split-instructions --apply` gives three things:
    - an `AGENTS.md` with the same text;
    - a `CLAUDE.md` that starts with `@AGENTS.md`;
    - a list of the lines that name Claude Code.
  - `split-instructions --apply` refuses when `AGENTS.md` exists, and changes nothing.
  - `check.py` fails on each of these:
    - drifted skill copies;
    - a missing `@AGENTS.md` line;
    - an expanded file over 24,000 bytes.
  - `check.py` passes on each of these:
    - clean repositories for each set of tools, an Antigravity-only one with no `CLAUDE.md`
      included;
    - a Claude-only repository with an unrelated `AGENTS.md`.
- **Verification:**
  - `python3 -m unittest discover -s tests`

T5 to T7 are pull request 3.

### T8 — Agent roles and renderers

- **Status:** Complete
- **Depends on:** T6, and Antigravity's documentation (decision 6)
- **Objective:** Move the five agents to `kit/roles/`, and write the Claude Code and Antigravity
  renderers.
- **Success criteria:**
  - The Claude Code output is byte-identical to the agent files after pull request 3.
  - The Antigravity output uses only tool names in Antigravity's documentation. The owner's
    tests in T11 confirm them.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T9 — Hook adapters and Antigravity's wiring

- **Status:** Complete
- **Depends on:** T5, and Antigravity's documentation (decision 6)
- **Objective:**
  - Add `--format` and the Antigravity adapter to both hook scripts.
  - Write and merge the `agent-workflow` group in `.agents/hooks.json`, with both hooks and their
    timeouts.
  - Add the deny baseline for Antigravity, hooking the file-read tools Antigravity's documentation
    names as well as `run_command`.
- **Success criteria:**
  - The existing Claude Code hook tests pass unchanged.
  - New tests feed Antigravity's documented payloads and check that:
    - every answer carries a `decision`;
    - stdout never carries anything else;
    - edits under `.agent-workflow/` get `ask`;
    - the repository is found from the script's location, both from a subfolder and from a
      worktree.
  - Running `sync --apply` twice changes nothing the second time, and the repository's own hook
    groups are kept.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T10 — The workspace guard, after pull request 4 merges

- **Status:** Complete
- **Depends on:** pull request 4 merged
- **Objective:** The owner reinstalls the workspace guard from the merged kit, because pull
  request 4 changes the guard script. `sync` says so, with the expected kit commit.
- **Success criteria:**
  - After the reinstall, `check-workspace-guard` reports it current.
- **Verification:**
  - `check-workspace-guard`, run by the owner

### T11 — Review, documentation and the live check (pull request 4)

- **Status:** Complete
- **Depends on:** T7, T8, T9
- **Objective:** Update the README and `docs/workflow.md`, and run the reviewer on the whole diff.
  Then the owner runs Antigravity sessions in two scratch public repositories, one synced with
  `--tools antigravity` and one with `--tools claude,antigravity`.
  - In the same sessions, the owner checks the facts marked **(T1)**. Where one differs from the
    documentation, this session fixes the files and the owner tests again.
  - The owner may skip any check that they judge could break Antigravity's or Gemini's terms. The
    log records which were skipped.
- **Success criteria:**
  - The guard refuses each of these:
    - an edit on `main`;
    - a `git commit` on `main` through `run_command`;
    - a push to `main`;
    - an edit by a subagent;
    - an edit in a headless `agy -p` run;
    - an edit on `main` in a session started in a subfolder.
  - The guard asks before an edit to `.agent-workflow/config.json`.
  - A worktree branch can be edited.
  - A Stop check slower than 30 seconds that broke holds the session once.
  - A skill and a subagent are listed and used.
  - The session can quote a line from the decisions index and from the unattended-agent rule, with
    no read of either file in its tool log.
  - The Antigravity-only repository has no `.claude/` folder, and it passes `check.py`.
  - A Claude Code session picks up a handoff that the Antigravity session wrote, and the other way
    round.
  - A dry-run sync on one real kit repository shows only the changes listed under "The pull
    requests". Its output is summarised in the log and kept in full in the owner's private records.
- **Verification:**
  - The owner's observations and the dry-run summary, recorded in the log

The execution log lives beside this file, in `2026-12-10-agent-workflow-log.md`, under the rules in
§8.

## Completion summary

- **Delivered:** the kit as `agent-workflow`, for Claude Code and Antigravity, alone or together,
  in five pull requests and two plan updates.
  - Pull request 1 renamed the repository (T2).
  - Pull request 2 taught every script both layouts, and the owner reinstalled the workspace guard
    (T3, T4).
  - Pull request 3 moved the kit's own files to `.agent-workflow/`, named each repository's tools,
    and added Antigravity's instructions, rules and skill copies (T5 to T7).
  - Pull request 4 added the agents from one source per role, both hooks in Antigravity's format,
    the kit's group in `.agents/hooks.json` and the deny baseline in Antigravity (T8, T9). The owner
    then reinstalled the workspace guard (T10).
  - Pull request 5 fixed the `Explore` name and recorded what the owner's checks in Antigravity
    showed. Every T11 check passed (T1, T11).
  - The move's sync asks went to the seven kit repositories, and five have synced. The owner's
    local checkout moved to its new name, and its worktrees were relinked (the rest of T2).
- **Deviations from the approved plan:**
  - Decision 6: no session ran `agy`. The Antigravity side was written from its documentation,
    and the owner ran T1's facts and T11's checks in Antigravity.
  - The move writes the stubs into every moved repository, and every hook `REVIEW` exits non-zero.
    The log gives the reasons for both.
  - The manifest records each rendered file's `sha256`, at the Agentic workflow lead's request, so
    the baseline report can compare files without running the kit.
  - In Antigravity, edits under `.agent-workflow/` get `force_ask`, not `ask`, and the agents get
    `manage_task` with the shell. The sync rewrites the kit's hook group whenever every hook in it
    is a kit hook.
  - `git worktree repair` needed each moved worktree's path. With no paths it relinked none.
- **Follow-ups:**
  - Two kit repositories have not synced. Their asks are open and name the new path.
  - Each moved repository drops its stubs with `workflow-kit drop-stubs` once no line names an old
    path. The repository that holds the baseline report waits until the report stops reading the old
    layout. A later kit
    release stops writing stubs once every repository has dropped them.
  - Known gaps, recorded in the README and the log:
    - the guard doesn't see Antigravity's `run_workflow`;
    - the agents' prompts say "Bash";
    - the guard doesn't deny writing the `.env` files in Antigravity.
- **Review:**
  - Each pull request had a fresh reviewer before it was opened. Pull request 3 had a re-review,
    and the sync asks' text had one too.
  - Major findings were reproduced before they were fixed, as failing tests where code was
    involved:
    - pull request 3: two;
    - pull request 4: two (the Stop hook after a cancel, and the kit's hook group);
    - the sync asks: two (a wrong claim about the lock's `tools` field, and one repository's
      `gc.py` step).
  - Details are in the log. No finding was left unconfirmed.
- **Checks:** pull request 5's final records: `python3 -m unittest discover -s tests` exit 0 (229
  tests, OK), `uvx ruff@0.17.4 check .` exit 0. `check-workspace-guard` reported the guard current
  after the reinstall and after the folder move.
- **Missed by:** n/a. The `Explore` name was found by the owner's checks in T11, which exist to find
  that kind of difference.
