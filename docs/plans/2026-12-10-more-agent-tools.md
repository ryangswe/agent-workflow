# More agent tools: the kit for Antigravity and Codex as well as Claude Code

- **Date:** 2026-12-10 (draft 3, after two fresh reviews)
- **Status:** Draft
- **Branch:** `plan/multi-vendor`
- **Source:** the owner's request of 2026-12-10 to let the kit run a workflow on Google's
  Antigravity or OpenAI's Codex, alone or beside Claude Code, and their question about renaming the
  repository.
- **Owner time, total:** about 75 minutes. That covers the choices below, the live check in
  Antigravity (T8) and the rename, if the owner wants one (T10).

## Goal

The kit writes the same workflow for three agent tools: Claude Code, Google's Antigravity CLI
(`agy`) and OpenAI's Codex CLI. Each repository says which tools it uses. From one source, the kit
writes a shared instructions file, the skills, the agents, the always-on rule and the hooks for
each tool the repository names. After this work, a session in Antigravity follows the same plans,
decisions, handoffs, checkpoint, branch guard and review rules as a Claude Code session. It can
also pick up a handoff that a Claude Code session wrote, and the other way round.

Antigravity comes first. Codex support is optional and separate (T9, choice 1).

Claude Code stays switched on in every repository in this plan. The hook scripts, `check.py` and
the lock live under `.claude/`, and `check.py` reads `CLAUDE.md`. A repository worked only in
Antigravity therefore still carries a one-line `CLAUDE.md` and the `.claude/` folder, which do
nothing there. Making Claude Code optional is a later step.

This plan does not build the following.

- One session that hands tasks to workers from another vendor.
- A skill that asks another model family for a review.
- User-level guards for Antigravity or Codex, the equivalent of `install-workspace-guard`. They
  change the user's machine and are a later step.

## What each pull request changes for the seven existing repositories

Every repository today names only Claude Code. Each pull request below still reaches all seven on
their next `sync`, as follows.

- **Pull request 1 (T2 to T4)** rewords the managed skills, agents and checklists so they name "the
  instructions file" rather than `CLAUDE.md`. It moves model names out of the role text. It drops
  `argument-hint` from the `handoff` skill. It changes `check.py`, with no new failures for a
  repository that names only Claude Code. The commit message lists these.
- **Pull request 2 (T5 to T8)** regenerates the five agent files from the new role sources. A test
  pins them byte-identical to the files after pull request 1. It also changes both hook scripts,
  with the Claude Code behaviour unchanged. After it, `check-workspace-guard` reports the user-level
  guard copy as out of date until `install-workspace-guard` runs again. `sync` says so.
- **Pull request 3 (T9)** changes nothing for them.

No repository gets an Antigravity or Codex file until it runs `sync --add-tool`.

## What exists today

- `workflow-kit` copies files from `kit/files/` (managed) and `kit/seeds/` (seeded) into a
  repository, by level. `.claude/workflow.lock.json` records the level and the hash of every
  managed file. Every command reads a file's bytes through `source(entry)`, so each manifest entry
  is one kit file. `sync` writes seeds only on a level upgrade. `merge_settings()` wires the two
  hooks and the deny rules into `.claude/settings.json`.
- Both `CLAUDE.md` seeds load the decisions index with a Claude Code import,
  `@docs/decisions.md`. The index has its own 20,000-byte budget, apart from `CLAUDE.md`'s
  14,336 bytes.
- `.claude/rules/unattended-agent-prs.md` is an always-on safety rule: pull requests from
  unattended agents are read as diffs only.
- `stop-checks.py` prints `{"systemMessage": …}` when a check is newly failing at the session's
  start, and exits 2 to hold a session.
- "Read-only" agents in Claude Code (reviewer, planner, architect, Explore) hold `Bash`, so they are
  read-only by instruction in Claude Code too.
- The kit is standard-library Python 3.9 with no YAML parser or TOML writer. `check.py` has a small
  frontmatter reader.

## The other tools' contracts this plan relies on

These were read on 2026-12-10 from each vendor's own documentation: antigravity.google/docs
(customization discovery, rules, skills, subagents, hooks, the headless CLI, the Claude Code
migration page), OpenAI's Codex docs (AGENTS.md, skills, subagents, hooks, non-interactive mode,
now served from learn.chatgpt.com) and code.claude.com/docs (memory, skills, subagents). A second
reader re-checked the load-bearing claims. Nothing has been run yet. T1 checks the points marked
**(T1)** on a real machine.

### Instructions and rules

- Antigravity reads `AGENTS.md` and `GEMINI.md` in the workspace folder and each parent up to the
  repository root, plus `.agents/rules/*.md`. `AGENTS.md` and `GEMINI.md` have no frontmatter. A
  rule file needs `trigger: always_on` in its frontmatter to load every time.
- Antigravity cuts each file at 24,000 bytes, counted after `@[label](path)` includes are expanded.
  All always-on rules share a 20,000-token budget with the user's global rules, and over it the
  largest files become pointers. `@path` without a label does not include a file. It only becomes a
  path reference.
- Codex reads `AGENTS.override.md` or `AGENTS.md`, one per folder, from the repository root down to
  the working folder. It stops at 32 KiB in all and has no includes.
- Claude Code v2.1.277 and later reads `AGENTS.md` itself, but by default only when there is no
  `CLAUDE.md`. A `CLAUDE.md` holding `@AGENTS.md` imports it in every session. Imports nest up to
  four hops, so an `@docs/decisions.md` line inside `AGENTS.md` still loads in Claude Code.
- None of the three reads the others' native file.

### Skills

- All three use `SKILL.md` with `name` and `description` frontmatter.
- Antigravity and Codex read `.agents/skills/<name>/SKILL.md`. Claude Code reads only
  `.claude/skills/<name>/SKILL.md`.
- Antigravity's `name` must match the folder. Its docs list no other fields for repository skills.

### Agents

- **Antigravity** reads Markdown in `.agents/agents/<name>.md`. The frontmatter has `name`,
  `description`, an optional `tools` allowlist, `model` (`inherit`, `pro` or `flash`), and
  `mainAgent` and `subagent`. The body is the system prompt. The main agent may start a subagent on
  its own, and several can run at once. The docs warn that a misspelled tool name may hang a
  subagent. The documented tools include `read_file`, `write_file`, `edit_file` and `run_command`
  **(T1: every tool name, including the search, list and web tools)**.
- **Codex** reads one TOML file per agent in `.codex/agents/`, with `name`, `description`,
  `developer_instructions`, and optionally `model` and `model_reasoning_effort`. An agent inherits
  the parent's sandbox and approvals. Only feature keys such as `features.shell_tool = false`
  remove a capability, and none removes file edits.

### Hooks

| | Claude Code | Codex | Antigravity |
|---|---|---|---|
| File | `.claude/settings.json` | `.codex/hooks.json` | `.agents/hooks.json`, a map of named hook groups |
| Before a tool runs | `PreToolUse` | `PreToolUse` | `PreToolUse` |
| Shell tool and command | `Bash`, `tool_input.command` | `Bash`, `tool_input.command` | `run_command`, `toolCall.args.CommandLine` |
| Edit tools and path | `Edit`/`Write`/`NotebookEdit`, `tool_input.file_path` | `apply_patch` (matched by `Edit` or `Write`), patch text in `tool_input.command` | `write_file` and `edit_file`, `toolCall.args.Path` **(T1: any others)** |
| Block | exit 2, reason on stderr | exit 2, reason on stderr, or JSON `permissionDecision: "deny"` | JSON on stdout, `decision` required: `{"decision": "deny", "reason": …}` |
| Keep working at Stop | exit 2 | exit 2 or `{"decision": "block"}` | `{"decision": "continue", "reason": …}` |
| Loop flag at Stop | `stop_hook_active` | `stop_hook_active` | `continuationActive` |
| Session id | `session_id` | `session_id` | `conversationId` |
| Payload's folder | `cwd` | `cwd` | `cwd`, which the docs say is not the hook process's own folder, and `workspacePaths` |
| Default timeout | 600 s | 600 s | 30 s, no documented maximum |
| Before it runs | nothing | only in a project the user trusts, and only after the user trusts each hook definition in `/hooks` | nothing documented |

Codex calls plain text on a hook's stdout invalid. Neither Codex nor Antigravity documents what a
crashed or timed-out hook does, or which folder an Antigravity hook process starts in **(T1)**.
Codex's docs also say tool hooks are not a complete enforcement boundary.

## Approach

- **Rejected:** using an existing generator instead of writing renderers. rulesync, Ruler and
  agentsync were compared on 2026-12-10. Ruler and agentsync have no hooks, and their Antigravity
  support is missing or out of date. rulesync covers instructions, skills, subagents and hooks for
  both tools. But it is a Node tool that target repositories can't run. It only renames hook events
  and copies their config, so each hook script would still get each tool's own input. It also put
  out three major versions in the three days before 2026-12-10. Instructions and skills need no
  generator, and the kit's own agent renderer is small. rulesync's event and field tables are a
  useful cross-check for T5 to T7.

### 1. Each repository names its tools

The lock gains `"tools"`. A missing field means `["claude"]`, so existing repositories stay as they
are. `init --tools claude,antigravity` and `sync --add-tool <tool>` set it, and `status` shows it.
`claude` can't be removed. Removing another tool is left for later, because `sync` never deletes
files today and would also have to unwire that tool's hooks.

The engine changes in three ways.

- A manifest entry gains a `tools` list beside `levels`, and is written when the repository names
  any of them.
- An entry may name a `render` function in place of a `source` file. Every command reads an
  entry's bytes through one `entry_bytes(entry, tools)` function, which replaces the direct
  `source(entry).read_bytes()` calls in `init`, `classify`, `sync` and `resolve`.
- A seed entry may name a `variant`: `claude-only` (written when the tools are exactly
  `["claude"]`) or `shared` (written otherwise). `--add-tool` writes the seeds of the new variant
  that are missing, the same way a level upgrade does, and never overwrites one. It skips the
  `shared` instruction seeds (`AGENTS.md` and the short `CLAUDE.md`) when `CLAUDE.md` already
  exists, because `split-instructions` makes those from the repository's own text.

- **Rejected:** a `tools` key in `.claude/workflow.json`. That file is seeded, so `sync` never
  rewrites it, and the tools decide which managed files exist, which is the lock's job.

### 2. One instructions file, and the decisions index in each tool

In a repository that names more than one tool, `AGENTS.md` holds the instructions. `CLAUDE.md`
becomes a short file whose first line is `@AGENTS.md`, and it keeps only what concerns Claude Code
alone, such as which agent runs on which model. A repository that names only Claude Code keeps its
`CLAUDE.md`.

Both files are seeded, so they belong to the repository. `sync --add-tool` doesn't move text. It
prints the steps. `workflow-kit split-instructions --apply` does the move once: it renames
`CLAUDE.md` to `AGENTS.md` and writes the short `CLAUDE.md`. It refuses when `AGENTS.md` already
exists, and says how to merge the two by hand. It then lists the lines it found that
name Claude Code, its models or its commands, for the user to move back by hand. New repositories
get the `shared` seeds already split.

The decisions index loads differently in each tool.

- **Claude Code** loads it through the `@docs/decisions.md` line, now inside `AGENTS.md`.
- **Antigravity** loads it through a managed rule, `.agents/rules/workflow-decisions.md`, with
  `trigger: always_on` and `@[decisions index](../../docs/decisions.md)`. It is a separate file, so
  the 24,000-byte cut applies to the index alone, which its own 20,000-byte budget already keeps
  below.
- **Codex** has no includes. The `shared` seed tells Codex to read `docs/decisions.md` at the start
  of a session. That is an instruction, not a load, and the README says so.

`check.py` gains these rules. It reads the tools from the lock, a missing lock or field meaning
`["claude"]`. Between `--add-tool` and the split it fails on the missing `@AGENTS.md` line, and
`sync` prints that ahead of time.

- When the tools go beyond Claude Code, `CLAUDE.md` must start with `@AGENTS.md`, and `AGENTS.md`
  plus `CLAUDE.md` are held to the existing budget, 14,336 bytes. A Claude-only repository that
  happens to have an unrelated `AGENTS.md` is not affected.
- For Antigravity, each always-on file must stay under 24,000 bytes after its includes are expanded.
  For Codex, `AGENTS.md` must stay under 32 KiB.
- A skill counts as named when either file names it.

### 3. The always-on rule

`unattended-agent-prs` is written as `.agents/rules/unattended-agent-prs.md` with
`trigger: always_on` for Antigravity, from the same text. `check_rules` accepts that header. For
Codex, the `shared` seed's `AGENTS.md` carries one line pointing to the rule, again by instruction
only.

### 4. Skills in two places, kept identical

When the repository names Antigravity or Codex, every skill is also written to `.agents/skills/`.
Both copies are managed files with their own lock hashes. `argument-hint` is dropped from
`handoff` (it only shows a hint in Claude Code's menu), so the two copies are byte-identical.
`check.py` fails when they differ. A repository that edits a kit skill on purpose edits both
copies, and the failure message says so.

- **Rejected:** symlinks from `.claude/skills/<name>` to `.agents/skills/<name>`. Claude Code
  supports them, but they break on Windows checkouts and in some upload paths, and the kit's hash
  logic assumes regular files.

### 5. Agents from a neutral source

Each kit agent gets one source file in `kit/roles/<name>.md`. Its frontmatter is a fixed, flat
format the kit's own reader parses: `name`, `description`, `tier` (`frontier`, `strong` or `fast`),
`access` (`read-only` or `edit`), and a `claude.` prefix on each of Claude Code's own fields, kept
in today's order. The body is the agent's prompt.

- **Claude Code** gets `.claude/agents/<name>.md`, byte-identical to the files after pull
  request 1, including the `Explore` agent's capitalised name.
- **Antigravity** gets `.agents/agents/<name>.md` with `subagent: true` and `mainAgent: false`. The
  tier sets `model`: `frontier` and `strong` give `pro`, and `fast` gives `flash`. The access sets
  `tools` from the names T1 recorded: `read-only` gets the read, search, list and web tools plus
  `run_command`, and `edit` adds the write tools. Antigravity's own Claude Code importer uses the
  same mapping.
- **Codex** (T9 only) gets `.codex/agents/<name>.toml`, written by hand with TOML escaping, with the
  body in `developer_instructions` and `model_reasoning_effort` set from the tier. No `model` is
  set, so the repository's Codex configuration chooses it.

In all three tools, a read-only agent that holds a shell is read-only by instruction. The README
says that once, for all three.

### 6. Hooks: one core, an adapter for each tool

The two hook scripts keep their logic and gain `--format claude|antigravity|codex`, with `claude`
as the default. An adapter turns each tool's input into the facts the logic uses: shell or edit,
the command, the file path, the repository folder, the session id and the loop flag. It then turns
the decision back into that tool's answer.

- **Antigravity.** The guard answers `{"decision": "deny", "reason": …}` or
  `{"decision": "allow"}` on stdout, always with a `decision`, and exits 0. The Stop check answers
  `{"decision": "continue", …}` to hold, or the "let it stop" answer T1 records, and reads
  `continuationActive`. Notices go to stderr, never to stdout. The scripts keep finding their
  repository from their own location, as they do today. The payload's `cwd` is used only to resolve
  relative commands and paths, as the guard already does with Claude Code's `cwd`.
- **Codex.** The input is almost Claude Code's. Edit paths come from the patch text (the
  `*** Add File:`, `*** Update File:`, `*** Delete File:` and `*** Move to:` lines). Nothing that
  isn't JSON goes to stdout.

`merge_settings()` gets siblings that write the kit's entries into `.agents/hooks.json` as one hook
group named `workflow-kit`, and into `.codex/hooks.json`. They keep the repository's own entries
and follow the same rules on exclusion and `REVIEW` notes. Both the baseline hook and the Stop hook
get an explicit timeout of 180 seconds, above the Stop checks' own 120-second ceiling, so
Antigravity's 30-second default never applies.

How the command finds the script depends on the folder T1 finds an Antigravity hook process starts
in. If it is anywhere inside the repository, a subfolder included, the command finds the root with
`git rev-parse --show-toplevel`. If it is outside, T1 escalates, because a guard that can't find
its script exits 0 and protects nothing.

The deny baseline (force-push, `sudo`, reading `.env` files) has no counterpart in the other tools.
If the owner chooses it (choice 4), the guard's non-Claude formats also refuse those commands.

### 7. What stays Claude Code only

The README and `docs/workflow.md` say this plainly. The desktop app's features, the workspace
guard, resuming an agent with `SendMessage`, and, unless choice 4 is taken, the deny baseline work
only in Claude Code. In Codex the decisions index and the always-on rule are read by instruction,
not loaded.

## Risks and open questions

- **The guards can fail open.** If an Antigravity or Codex hook crashes, times out or can't find
  its script, the tool may run anyway. The kit already treats the guard as a backstop, not a
  security boundary. T1 finds out what each failure does, and T8 checks that the guard is alive in
  a real session. The README tells users how to confirm it.
- **Codex starts unguarded.** Project hooks run only in a trusted project, and only after the user
  trusts each definition. A fresh clone or a new machine has no guard until then, and the docs don't
  say whether changing the script, rather than the definition, asks again. `sync` prints a reminder
  when it writes Codex hooks, and T9 tests a fresh clone.
- **A wrong Antigravity tool name hangs a subagent.** T1 records every tool name, and a test pins
  the renderer to that list.
- **Antigravity's shared rules budget.** At their byte budgets, the index, the instructions and
  the safety rule together use up to about 10,000 of the 20,000 tokens, which the user's own global
  rules also draw on. Over the
  budget, Antigravity turns the largest file into a pointer, most likely the index. The README
  says so.
- **Two copies of every skill.** They can't drift without `check.py` failing, at the cost of about
  16 KB of repeated text.
- **The rename.** See T10. A new repository would split the kit's history, and all seven
  repositories would have to move to it. Renaming in place keeps the history, and GitHub redirects
  the old name's git and web addresses as long as nothing new takes that name.

### The owner's choices

1. **Codex.** Should T9 be built now, or later? Recommendation: build Antigravity first and decide
   on Codex after T8.
2. **The rename.** Rename in place, keep the name, or start a new repository, and under what name?
   Recommendation: rename in place after T8, to a name that is free on GitHub and not already used
   for something else. Keep the plugin's name (`workflow`, so `/workflow:init` stays) and the
   `.claude/workflow*.json` file names.
3. **Where the hook scripts live.** Recommendation: they stay in `.claude/` for every tool for now.
   Moving them touches every repository and every wired settings file.
4. **The deny baseline outside Claude Code.** Should the guard also refuse force-pushes, `sudo` and
   `.env` reads in Antigravity and Codex? Recommendation: yes, in T7.
5. **The live check.** Will the owner run T8's session in a scratch public repository?

## Tasks

### T1 — Check the contracts on a real machine

- **Status:** Pending
- **Depends on:** None
- **Objective:** In a throwaway public repository, run `agy` with a minimal hook, skill, rule and
  agent, and record every fact marked **(T1)** above. That covers:
  - the folder a hook process starts in, including for a session started in a subfolder;
  - what Antigravity does with exit 0 and empty stdout (the missing or excluded script's answer),
    since `decision` is required;
  - whether `toolCall.args.Path` is absolute;
  - what a crash, a non-zero exit and a timeout do;
  - whether a 180-second `timeout` is honoured;
  - the Stop hook's "let it stop" answer;
  - every tool name, and which ones write;
  - whether hooks run in headless runs (`agy -p`) and for subagents' tool calls;
  - whether a `trigger: always_on` rule and an `@[label](path)` include load.

  For Codex, do the same only if the owner chooses T9.
- **Success criteria:**
  - Each fact is recorded in the plan's log, with the command that showed it.
- **Verification:**
  - The log names each check and its observed result.
- **Escalate if:** a hook process can start outside the repository, hooks don't run headless or
  for subagents, or the run needs anything beyond the user's existing sign-in.

### T2 — Make the kit's text tool-neutral

- **Status:** Pending
- **Depends on:** None
- **Objective:** In the managed skills, agents and checklists, replace "CLAUDE.md" with "the
  instructions file". Move model names out of the role text. Reword the other Claude Code
  mechanics in shared text, such as `SendMessage` in the architect's description and the
  `/checkpoint` slash form, so they read as "resume the same agent" and "the checkpoint skill".
  Paths under `.claude/` stay, because those files are there for every tool. Drop `argument-hint`
  from `handoff`.
- **Success criteria:**
  - `grep -n -E "CLAUDE\.md|SendMessage|/checkpoint"` over `kit/files/` finds only places where
    the Claude Code thing itself is meant.
  - The tests pass, updated where they pin the old text.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T3 — Tools in the lock and the sync engine

- **Status:** Pending
- **Depends on:** T2
- **Objective:** Add `tools` to the lock and manifest, `entry_bytes()`, `render` entries, seed
  `variant`s, `--tools`, `--add-tool` and the `status` line. Update the tests that assume every
  kit file is under `files/` or `seeds/` (`tests/test_kit.py`, around lines 967 and 1007). Update the plugin's
  `init` and `sync` skills to ask about and pass the tools.
- **Success criteria:**
  - A lock written by the current kit syncs to the expected post-T2 files and nothing else. A test
    uses a fixture of today's lock.
  - `--add-tool antigravity` adds only that tool's files and missing seeds, and leaves the
    instruction seeds alone when `CLAUDE.md` exists.
- **Verification:**
  - `python3 -m unittest discover -s tests`
  - A dry run (`sync` without `--apply`) on a copy of one real kit repository, showing only the
    expected changes

### T4 — Instructions, rule and skill copies

- **Status:** Pending
- **Depends on:** T1, T3
- **Objective:** Add the `shared` seeds, `split-instructions`, the decisions-index rule, the
  Antigravity copy of the always-on rule, the `.agents/skills/` copies and the new `check.py`
  rules.
- **Success criteria:**
  - On a copy of a kit repository's `CLAUDE.md`, `split-instructions --apply` gives an `AGENTS.md`
    with the same text, a `CLAUDE.md` that starts with `@AGENTS.md`, and a list of the lines that
    name Claude Code.
  - `split-instructions --apply` refuses when `AGENTS.md` exists, and changes nothing.
  - `check.py` fails on drifted skill copies, on a missing `@AGENTS.md` line and on an expanded file
    over 24,000 bytes. It passes on clean repositories for each set of tools, and on a Claude-only
    repository that has an unrelated `AGENTS.md`.
- **Verification:**
  - `python3 -m unittest discover -s tests`

T2 to T4 are pull request 1.

### T5 — Agent roles and renderers

- **Status:** Pending
- **Depends on:** T1, T3
- **Objective:** Move the five agents to `kit/roles/`, and write the Claude Code and Antigravity
  renderers.
- **Success criteria:**
  - The Claude Code output is byte-identical to the post-T2 agent files.
  - The Antigravity output uses only tool names T1 recorded.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T6 — Hook adapters

- **Status:** Pending
- **Depends on:** T1
- **Objective:** Add `--format` and the Antigravity adapter to both hook scripts.
- **Success criteria:**
  - The existing Claude Code hook tests pass unchanged.
  - New tests feed Antigravity's documented and T1-recorded payloads and assert the answers. Every
    answer carries a `decision`, and stdout never carries anything else.
  - The repository is still found from the script's location, and the payload's `cwd` only
    resolves relative paths, as a test shows from a subfolder and a worktree.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T7 — Wiring Antigravity's hooks

- **Status:** Pending
- **Depends on:** T6
- **Objective:** Write and merge the `workflow-kit` group in `.agents/hooks.json` with both hooks
  and their timeouts, with exclusion and `REVIEW` notes as for `.claude/settings.json`. Add choice
  4's rules if the owner takes it.
- **Success criteria:**
  - Running `sync --apply` twice changes nothing the second time.
  - The repository's own hook groups are kept.
- **Verification:**
  - `python3 -m unittest discover -s tests`

### T8 — Review, documentation and the live check (pull request 2)

- **Status:** Pending
- **Depends on:** T4, T5, T7
- **Objective:** Update the README and `docs/workflow.md`, run the reviewer on the whole diff, then
  have the owner run Antigravity sessions in a scratch public repository synced with
  `--tools claude,antigravity`.
- **Success criteria:**
  - The guard refuses an edit on `main`, a `git commit` on `main` through `run_command` and a push
    to `main`. It also refuses an edit made by a subagent and one made in a headless `agy -p` run.
  - The guard also refuses an edit on `main` in a session started in a subfolder.
  - A worktree branch can be edited.
  - A Stop check slower than 30 seconds that broke holds the session once.
  - A skill and a subagent are listed and used.
  - The session can quote a line from the decisions index and the unattended-agent rule, with no
    read of either file in its tool log.
  - A Claude Code session picks up a handoff the Antigravity session wrote, and the other way
    round.
  - A dry-run sync on one real kit repository shows only the changes listed under "What each pull
    request changes".
- **Verification:**
  - The owner's observations and the dry-run output, recorded in the log

### T9 — Codex (pull request 3, only if the owner chooses it)

- **Status:** Pending
- **Depends on:** T8, choice 1
- **Objective:** Run T1's checks for Codex. Add its renderer, its adapter (including paths from
  patch text), its wiring with the trust reminder, and its `shared` seed lines. Then run T8's live
  check in Codex.
- **Success criteria:**
  - T8's checks pass in Codex, except that read-only roles are asked, not forced, to stay read-only.
  - In a fresh clone, the guard is shown to be off until the hooks are trusted and on afterwards,
    and the README says so.
  - It is recorded whether `codex exec` runs the hooks.
- **Verification:**
  - The tests and the owner's live check

### T10 — Rename the repository (only if the owner chooses it)

- **Status:** Pending
- **Depends on:** T8, choice 2
- **Objective:** Check that the new name is free, rename the GitHub repository, and update
  everything that doesn't follow GitHub's redirect.
  - The marketplace's `name` in `.claude-plugin/marketplace.json`, with a remove-and-re-add step in
    the README for anyone who installed the plugin under the old name.
  - The title and install lines in `README.md`, `CLAUDE.md`'s title, `docs/workflow.md`, the
    marketplace and plugin descriptions that say "for Claude Code", and the seed link in
    `docs/decisions/process.md`. New repositories only, since seeds aren't rewritten.
  - The owner's own tools that name the repository. They are listed outside this public repository.
- **Success criteria:**
  - `git fetch` works in an existing clone that still uses the old address.
  - Removing the old marketplace, adding the new one and installing `workflow` works.
  - `sync` from the renamed checkout works in one kit repository.
- **Verification:**
  - The three steps above, recorded in the log

The execution log lives beside this file, in `2026-12-10-more-agent-tools-log.md`.

## Completion summary

- **Delivered:**
- **Deviations from the approved plan:**
- **Follow-ups:**
- **Review:**
- **Checks:**
- **Missed by:** n/a
