# agent-workflow: the kit for Antigravity as well as Claude Code

- **Date:** 2026-12-10 (draft 4: the owner's choices applied to draft 3, which passed two fresh
  reviews)
- **Status:** Draft
- **Branch:** `plan/multi-vendor`
- **Source:** the owner's request of 2026-12-10 to make the kit usable by agent tools other than
  Claude Code, and their answers to draft 3's choices on the same day.
- **Owner time, total:** about 60 minutes. That covers the remaining choice, the live check in
  Antigravity (T9), and the local folder move after the rename (T2).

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
  user's machine and is a later step.

## Decided by the owner on 2026-12-10

1. Codex is not integrated.
2. The repository and the project are renamed to `agent-workflow`, in place.
3. The kit's own files leave `.claude/`, so that the kit works for tools that aren't Claude Code.
   Only the files that a tool itself must find stay in that tool's folder.
4. Open: see "The owner's remaining choice".
5. The owner runs the live check (T9).

The session that drafted this plan builds it. The Agentic workflow lead may take the kit over for
maintenance later.

## What each pull request changes for the seven existing repositories

Every repository today names only Claude Code.

- **Pull request 1 (T2)** renames the repository. It changes nothing in the repositories, because
  GitHub redirects the old name.
- **Pull request 2 (T3 to T6)** changes four things on their next `sync`.
  - The managed text names "the instructions file" rather than `CLAUDE.md`.
  - The kit's own files move from `.claude/` to `.agent-workflow/`. `sync` moves them and rewires
    the hook commands in `.claude/settings.json`. It leaves a stub at `.claude/workflow/check.py`
    that runs the new check, so CI doesn't break.
  - Each repository changes one line in its own CI file or `package.json` to call
    `.agent-workflow/check.py`. `sync` prints that line. After that, the stub can be excluded.
  - The user-level workspace guard needs `install-workspace-guard` again. `sync` says so.
- **Pull request 3 (T7 to T9)** regenerates the five agent files from the new role sources, and a
  test pins them byte-identical to the files after pull request 2. It changes both hook scripts,
  with their behaviour in Claude Code unchanged.

No repository gets an Antigravity file until it runs `sync --add-tool antigravity`.

## What exists today

- `workflow-kit` copies files from `kit/files/` (managed) and `kit/seeds/` (seeded) into a
  repository, by level. Every command reads a file's bytes through `source(entry)`, so each
  manifest entry is one kit file. `sync` writes seeds only on a level upgrade. `merge_settings()`
  wires the two hooks and the deny rules into `.claude/settings.json`. It already rewrites hook
  commands that earlier kits wired.
- The kit's own files are all under `.claude/`:
  - the seeded config, `.claude/workflow.json`;
  - the lock, `.claude/workflow.lock.json`;
  - `check.py` and `gc.py`, in `.claude/workflow/`;
  - the two hooks, in `.claude/hooks/`;
  - `.claude/review-checklists.md`;
  - the always-on rule, `.claude/rules/unattended-agent-prs.md`.
- Outside this repository, the same paths are named by:
  - the seven repositories' CI files (six workflow files and one `package.json`), which call
    `python3 .claude/workflow/check.py`;
  - the user-level workspace guard, which finds kit repositories by `.claude/workflow.lock.json`;
  - the owner's monthly baseline report.
- Both `CLAUDE.md` seeds load the decisions index with a Claude Code import,
  `@docs/decisions.md`. The index has its own 20,000-byte budget, apart from `CLAUDE.md`'s
  14,336 bytes.
- The agents meant to be read-only in Claude Code (reviewer, planner, architect, Explore) hold
  `Bash`, so they are read-only by instruction.
- The kit is standard-library Python 3.9 with no YAML parser. `check.py` has a small frontmatter
  reader.

## Antigravity's contract this plan relies on

This was read on 2026-12-10 from antigravity.google/docs (customization discovery, rules, skills,
subagents, hooks, the headless CLI, and the Claude Code migration page), with code.claude.com/docs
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

  rulesync's event and field tables are a useful cross-check for T7 and T8.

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

**The move for existing repositories.** The first `sync` with the new kit does the following.

- It reads the old lock when there is no new one.
- It moves each kit file to its new path. A file edited in the repository is moved with its edits
  and reported, never overwritten.
- It moves the seeded config file as it is.
- It rewires the hook commands in `.claude/settings.json`, as it already does for commands that
  earlier kits wired.
- It leaves a managed stub at `.claude/workflow/check.py`, which runs `.agent-workflow/check.py`
  and prints a one-line notice.
- It prints the CI line to change.

A repository excludes the stub once its CI calls the new path. A later kit release stops writing
the stub, after all seven repositories have moved. The workspace guard's copy finds kit
repositories by either lock path. The plan's log lists the owner's own tools that name the old
paths, for the owner's workspace to update. That list stays outside this public repository.

- **Rejected:** `.agents/` for the kit's own files. Antigravity treats that folder as its own
  configuration, and the kit's scripts aren't Antigravity configuration.

### 2. Each repository names its tools

The lock gains `"tools"`. A missing field means `["claude"]`, so existing repositories stay as they
are. The list can be `["claude"]`, `["antigravity"]` or both. `init --tools …` and
`sync --add-tool <tool>` set it, and `status` shows it. Removing a tool is left for later, because
`sync` never deletes files today, and removing a tool would also have to unwire its hooks.

The engine changes in three ways.

- A manifest entry gains a `tools` list beside `levels`, and is written when the repository names
  any of them.
- An entry may name a `render` function in place of a `source` file. Every command reads an entry's
  bytes through one `entry_bytes(entry, tools)` function. It replaces the direct
  `source(entry).read_bytes()` calls in `init`, `classify`, `sync` and `resolve`.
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

- With Antigravity named, `AGENTS.md` must exist and stay under 24,000 bytes after its includes
  are expanded. Each always-on rule must too.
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
  request 2, including the `Explore` agent's capitalised name.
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

- The guard prints `{"decision": "deny", "reason": …}` or `{"decision": "allow"}` on stdout, always
  with a `decision`, and exits 0.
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
- the deny baseline, unless the owner's remaining choice extends it.

## Risks and open questions

- **The guard can fail open in Antigravity.** If a hook crashes, times out or can't find its
  script, the tool may run anyway. The kit already treats the guard as a backstop, not a security
  boundary. T1 finds out what each failure does, and T9 checks that the guard is alive in real
  sessions. The README tells users how to confirm it.
- **The move touches all seven repositories at once.** Each needs one CI line changed, and the stub
  keeps CI passing until then. The moves go out as one `sync` ask per repository to its lead, in
  the usual way.
- **A wrong Antigravity tool name hangs a subagent.** T1 records every tool name, and a test pins
  the renderer to that list.
- **Antigravity's shared rules budget.** At their byte budgets, the index, the instructions and the
  safety rule together use up to about 10,000 of the 20,000 tokens. The user's global rules also
  draw on that budget. Over it, the largest file, most likely the index, becomes a pointer. The
  README says so.
- **Two copies of every skill** in a repository that names both tools. They can't drift without
  `check.py` failing. The cost is about 16 KB of repeated text.

### The owner's remaining choice

**Should the deny baseline also apply in Antigravity, or be left to each project?** It covers
force-pushes, `sudo`, and reading the files that hold real secrets (`.env`, `.env.local`,
`.env.*.local` and `.env.production`).

In Claude Code it already works per project. Every repository gets the rules by default and drops
any of them by listing it under `permissions_deny_opt_out` in its config.

Recommendation: do the same in Antigravity.

- A repository that names Antigravity gets the same rules by default, and drops them with the same
  opt-out list. That keeps one policy for both tools, so a secret file is protected the same way
  whichever tool opens it.
- If T1 finds a project-level deny list in Antigravity's own permission settings, the rules go
  there. If not, the guard's Antigravity format refuses those commands.
- The cost is a small part of T8.

## Tasks

### T1 — Check Antigravity's contract on a real machine

- **Status:** Pending
- **Depends on:** None
- **Objective:** In a throwaway public repository, run `agy` with a minimal hook, skill, rule and
  agent. Record every fact marked **(T1)** above. That covers:
  - the folder a hook process starts in, including for a session started in a subfolder;
  - what a crash, a non-zero exit, a timeout, and exit 0 with empty stdout each do;
  - whether a 180-second `timeout` is honoured;
  - the Stop hook's "let it stop" answer;
  - every tool name, which of them write, and whether `Path` is absolute;
  - whether hooks run in headless runs (`agy -p`) and for subagents' tool calls;
  - whether a `trigger: always_on` rule and an `@[label](path)` include load;
  - where Antigravity puts worktrees, if anywhere;
  - whether there is a project-level permission deny list.
- **Success criteria:**
  - Each fact is recorded in the plan's log, with the command that showed it.
- **Verification:**
  - The log names each check and its observed result.
- **Escalate if:** a hook process can start outside the repository, hooks don't run headless or
  for subagents, or the run needs anything beyond the user's existing sign-in.

### T2 — Rename the repository to `agent-workflow` (pull request 1)

- **Status:** Pending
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
  - **Outside this repository:** the owner's workspace tools that name the repository, listed
    outside this public repository, and the local folder. These are updated when no session is
    working in the old folder.
- **Success criteria:**
  - `git fetch` works in an existing clone that still uses the old address.
  - Adding the new marketplace and installing `workflow` works.
  - `sync` from the renamed checkout works in one kit repository.
- **Verification:**
  - The three steps above, recorded in the log

### T3 — Make the kit's text tool-neutral

- **Status:** Pending
- **Depends on:** None
- **Objective:**
  - In the managed skills, agents and checklists, replace "CLAUDE.md" with "the instructions
    file".
  - Move model names out of the role text.
  - Reword the other Claude Code mechanics in shared text, such as `SendMessage` in the architect's
    description and the `/checkpoint` slash form.
  - Drop `argument-hint` from `handoff`.
- **Success criteria:**
  - `grep -n -E "CLAUDE\.md|SendMessage|/checkpoint"` over `kit/files/` finds only places where the
    Claude Code thing itself is meant.
  - The tests pass, updated where they pin the old text.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T4 — The `.agent-workflow/` folder and the move

- **Status:** Pending
- **Depends on:** T3
- **Objective:**
  - Move the kit's own files to their new paths in `kit/` and in the manifest.
  - Update every path inside the scripts, skills, seeds, README and tests.
  - Write the move in `sync`: the rewiring of `.claude/settings.json`, the stub and the CI notice.
  - Teach the workspace guard both lock paths.
- **Success criteria:**
  - A test repository made by today's kit, with one edited kit file, syncs to the new layout:
    - the edit is kept and reported;
    - the hooks are rewired;
    - the stub runs the new check.
  - A second `sync --apply` changes nothing.
  - The workspace guard finds kit repositories by the old lock and by the new one.
- **Verification:**
  - `python3 -m unittest discover -s tests`
  - A dry run on a copy of one real kit repository, showing only the expected changes

### T5 — Tools in the lock and the sync engine

- **Status:** Pending
- **Depends on:** T4
- **Objective:**
  - Add `tools` to the lock and the manifest, with `entry_bytes()`, `render` entries and seed
    `variant`s.
  - Add `--tools`, `--add-tool` and the `status` line.
  - Update the tests that assume every kit file is under `files/` or `seeds/`
    (`tests/test_kit.py`, around lines 967 and 1007).
  - Update the plugin's `init` and `sync` skills to ask about the tools and pass them.
- **Success criteria:**
  - A lock with no `tools` field syncs to the same files as it did before T5.
  - `--add-tool antigravity` adds only Antigravity's files and the missing seeds. It leaves the
    instruction seeds alone when `CLAUDE.md` exists.
  - `init --tools antigravity` writes no `.claude/` file and no `CLAUDE.md`.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T6 — Instructions, rules and skill copies

- **Status:** Pending
- **Depends on:** T1, T5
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
    - clean repositories for each set of tools;
    - a Claude-only repository with an unrelated `AGENTS.md`.
- **Verification:**
  - `python3 -m unittest discover -s tests`

T3 to T6 are pull request 2.

### T7 — Agent roles and renderers

- **Status:** Pending
- **Depends on:** T1, T5
- **Objective:** Move the five agents to `kit/roles/`, and write the Claude Code and Antigravity
  renderers.
- **Success criteria:**
  - The Claude Code output is byte-identical to the agent files after pull request 2.
  - The Antigravity output uses only tool names that T1 recorded.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T8 — Hook adapters and Antigravity's wiring

- **Status:** Pending
- **Depends on:** T1, T4
- **Objective:**
  - Add `--format` and the Antigravity adapter to both hook scripts.
  - Write and merge the `agent-workflow` group in `.agents/hooks.json`, with both hooks and their
    timeouts.
  - Add the deny baseline for Antigravity, if the owner chooses it.
- **Success criteria:**
  - The existing Claude Code hook tests pass unchanged.
  - New tests feed Antigravity's documented and T1-recorded payloads and check that:
    - every answer carries a `decision`;
    - stdout never carries anything else;
    - the repository is found from the script's location, both from a subfolder and from a
      worktree.
  - Running `sync --apply` twice changes nothing the second time, and the repository's own hook
    groups are kept.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T9 — Review, documentation and the live check (pull request 3)

- **Status:** Pending
- **Depends on:** T6, T7, T8
- **Objective:** Update the README and `docs/workflow.md`, and run the reviewer on the whole diff.
  Then the owner runs Antigravity sessions in two scratch public repositories, one synced with
  `--tools antigravity` and one with `--tools claude,antigravity`.
- **Success criteria:**
  - The guard refuses each of these:
    - an edit on `main`;
    - a `git commit` on `main` through `run_command`;
    - a push to `main`;
    - an edit by a subagent;
    - an edit in a headless `agy -p` run;
    - an edit on `main` in a session started in a subfolder.
  - A worktree branch can be edited.
  - A Stop check slower than 30 seconds that broke holds the session once.
  - A skill and a subagent are listed and used.
  - The session can quote a line from the decisions index and from the unattended-agent rule, with
    no read of either file in its tool log.
  - The Antigravity-only repository has no `.claude/` folder, and it passes `check.py`.
  - A Claude Code session picks up a handoff that the Antigravity session wrote, and the other way
    round.
  - A dry-run sync on one real kit repository shows only the changes listed under "What each pull
    request changes".
- **Verification:**
  - The owner's observations and the dry-run output, recorded in the log

The execution log lives beside this file, in `2026-12-10-agent-workflow-log.md`.

## Completion summary

- **Delivered:**
- **Deviations from the approved plan:**
- **Follow-ups:**
- **Review:**
- **Checks:**
- **Missed by:** n/a
