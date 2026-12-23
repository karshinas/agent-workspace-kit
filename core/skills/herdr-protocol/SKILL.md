---
name: herdr-protocol
description: The shared rules every multi-agent skill follows under Herdr (hc) — how to dispatch workers, what every brief must contain, the handoff file format, waiting and verifying, engine failover from roles.json, and the stateless resume handshake. Use when dispatching, supervising or resuming Herdr workers (multi-agent-feature-development, jira-work, jira-test, review-driven-optimization).
---

# Herdr Protocol

One definition of how agents work together. Workflow skills say *what* to do; this says *how* workers are run. Project values (base branch, check commands, apps) come from `AGENTS.md` → **Project facts**.

## 1. Dispatch

**Never spawn in-process subagents** (Claude `Task`/`Agent`, AGY `invoke_subagent`, Codex background tasks): they are invisible in the Herdr GUI/mobile and break failover. Every worker is a Herdr terminal:

```bash
hc run --bg --name <worker-name> --label task=<task> --label role=<role> --cwd <repo-path> <role> "<brief>"
```

Codex's project `PreToolUse` hook adds `--parent "$HC_TERMINAL_ID"` to Bash `hc run` commands. If the current Codex session is not running inside a Herdr terminal, the hook blocks the dispatch instead of creating an unparented terminal.

- `<role>` is a template in `~/.config/herdr-core/templates/` (`tech-lead`, `developer`, `reviewer`, `qa`, `git-sync`, `ticket-analyst`, `interviewer`).
- **Task-Scoped Terminal Names (Mandatory)**: Name workers `<role>-<task>[-<ticket>]` (e.g. `lead-<task>`, `interview-<task>`, `dev-<task>-T03`, `rev-<task>-T03`, `qa-<task>-T03`) so concurrent tasks and sessions NEVER collide in Herdr. Keep names within 32 chars (`[a-z0-9-_]`), abbreviating the task slug if necessary.
- **Labels (`--label`)**: Tag every terminal with `--label task=<task> --label role=<role>`.
- **Zero Cross-Task Interference**: Agents and coordinators are strictly forbidden from inspecting, sending input to, modifying, or killing terminals that belong to another task slug. You only manage terminals matching your own active task.
- **Working Tree Isolation (`--cwd`)**: When concurrent tasks exist, run `git-sync` with a dedicated Git Worktree (`git worktree add .worktrees/<task> -b feature/<task> origin/<base>`). Set `--cwd <repo>/.worktrees/<task>` for all task workers so parallel sessions never collide on branch checkouts or uncommitted files. Clean up with `sync-branch` → Worktree Removal (never a bare `git worktree remove`).
- **Targeted Staging (Ban `git add .` / `git commit -a`)**: Workers must stage only the specific files modified within their ticket's scope (`git add <file1> <file2>`). Running blanket `git add .`, `git add -A`, or `git commit -a` is strictly forbidden to prevent accidental inclusion of untracked files or other workers' changes.
- **Supervisor:** the AI CLI Agent Supervisor is the only supervisor model (no script loop). The PM runs `agentkit supervise`, which spawns the `sup-<alias>` terminal (role `supervisor`, see `ai-agent-supervisor`), which spawns `lead-<alias>` as its child, so the Lead's parent is the supervisor, not the PM. Workers stay children of the Lead.
- Only if `hc` is missing (`command -v hc` is empty) may you use the engine's native subagent tool, with the same brief and handoff rules.
- Spawn agents only when parallel work saves time; a one-file change needs no team. Never let two workers edit the same file at once.
- **Never silently substitute or take over worker roles & Zero assumptions:** If worker dispatch fails (sandbox permissions, socket/daemon errors, offline server), you must **never** silently execute the worker's role or tasks yourself, and never assume the user wants you to bypass Herdr. If the Herdr daemon is stopped (`server stopped`), STOP IMMEDIATELY, report that Herdr is offline, and instruct the user to run `herdr` or `hc server start`. Only proceed with direct execution if the user explicitly gives approval.

## 2. The brief (mandatory, all seven)

Workers have no access to your conversation. Point a worker only at files inside the project (copy outside files into the task folder): reading outside it stops some engines at a permission prompt. Every brief states:

1. **Workspace:** `docs/task-plans/<task>/` and which files in it to read.
2. **Task:** the exact checklist (paste the ticket's "What to do").
3. **Inputs:** prior handoff files it depends on.
4. **Code pointers:** relevant source paths + line numbers. Start from `map_workspace.py . --module <name>` (the `codebase-map` skill).
5. **Output:** its handoff path, `docs/task-plans/<task>/handoff-<worker>.md`.
6. **Done when:** the acceptance criteria.
7. **Scope:** the only files/dirs it may touch (from `AGENTS.md` → Ownership); what it must not touch.

Also tell it: *print `DONE: <sub-task>` after each sub-task, and report with `hc send $HC_TERMINAL_ID "<worker>: <status>"`.* (not in a Lead brief given to `agentkit supervise --brief`: the Lead reports to its parent).

## 3. Handoff file (written before a worker reports done)

```markdown
## Handoff — <worker> — <ticket> — <date>
**Status:** completed | partial | blocked
**Inputs read:** <files>
**Changed:** <path — what — why>
**Verified:** <finding — evidence: file:line, command output, screenshot>
**Inferred:** <finding without direct evidence, marked as inferred>
**Checks:** <command → passed / failed / not run>
**Blockers / user input needed:** <or none>
**Notes for next agent:** <what the next worker needs that the code doesn't show>
```

No handoff file = the work counts as **partial**.

## 4. Wait by ending your turn, then verify (never poll)

**Never run `hc wait <name>`, and a Lead never polls**: a coordinator busy waiting cannot receive messages. After dispatch, end your turn; the worker's `hc send` report wakes you. The tools below are for a single look, and `agentkit watch` is for the supervisor only:

```bash
# Automated live progress watch, prompt detection & failover alerting:
agentkit watch <name>
# or: python3 "$AGENT_WORKSPACE_KIT/scripts/watch_worker.py" <name>

# Manual supervisory tools:
hc read --lines 25 <name>   # inspect screen & check for prompts/questions
hc get <name>              # status
hc send <name> "<answer>"  # steer or answer a worker's question
```

- While a worker executes, stream milestones (`DONE: ...`, `PROGRESS: ...`) to the user.
- If a worker is blocked, waiting for input, or in a loop, steer it immediately with `hc send`.
- Read the handoff **and the changed files**. Never trust a summary alone.
- A `partial`/`blocked` handoff is never evidence for the next step. Keep it; don't discard partial work.
- If one worker is blocked, independent workers continue.
- Never claim a check, test or screenshot ran unless the tool actually ran it.
- **Only the developer runs the check commands** (lint, format, typecheck, test suite). Lead, reviewer and QA cite the developer's recorded output and send a missing or stale result back to a developer; a brief never asks them to re-run it.

### Worker Teardown

At ticket close, after the ticket is DONE and committed, end that ticket's workers. Skip it for BLOCKED or HARD-HALT tickets: keep the terminal for inspection (§8).

```bash
for w in dev-<task>-Txx rev-<task>-Txx qa-<task>-Txx; do hc kill "$w" >/dev/null 2>&1; hc rm "$w" >/dev/null 2>&1; done  # missing names are fine (rc 3); keep the trailing ls as the verdict
hc ls --all --label task=<task>   # PASS = none of the names above is listed (the Lead and other tickets' workers stay); one listed = FAIL, rerun the loop or report
```

Not when a worker reports: rework may go back to the same worker. Add any other worker the ticket spawned (e.g. git-sync-<task>) to the list. Never use `hc kill X && hc rm X` here: `hc kill` exits 3 when X is already gone. The loop's exit status is not the verdict; read the `hc ls --all` output.

## 5. Engine failover (`.agents/roles.json`)

Each role has an engine chain (e.g. `claude → agy → codex`) with model and flags configured to handle rate and quota limits.

1. Worker stops, or `hc get` shows `error`/`blocked` → `hc read --lines 30 <name>`.
2. Quota signs (`usage limit`, `rate limit`, `quota exceeded`, `insufficient credit`, `overloaded`, `429`) → respawn on the next engine in the role's chain:
   - **One-command failover:**
     ```bash
     agentkit failover <name>
     # or: python3 "$AGENT_WORKSPACE_KIT/scripts/failover.py" <name>
     ```
   - **Manual failover:**
     ```bash
     hc kill <name> && hc rm <name>
     hc run --bg --name <name> --cwd <repo-path> <next-engine-bin> <its base_flags> "Resume <ticket> per docs/task-plans/<task>/brief-<ticket>.md. Inspect git diff for work done so far. Write handoff-<name>.md."
     ```
3. Tests failing twice on the same step → respawn on a stronger model or higher effort (same chain).
4. Whole chain exhausted → mark the ticket `BLOCKED (QUOTA_EXHAUSTED)` in `PROGRESS.md`, tell the user, stop. Work is safe on disk and in git.

## 6. Stateless resume handshake

Any engine, any session, triggered by `"<task> + <workflow skill>"`:

1. Read `docs/task-plans/<task>/PROGRESS.md`: which tickets are DONE / IN-PROGRESS / TODO.
2. Read the plan, `clarifications.md`, and the latest handoffs in that folder.
3. `git status`, `git diff`, `git log -5`: what was written before the last session stopped.
4. Announce: *"Resuming <task>: T-01..T-02 done; T-03 in progress (steps 1–2 ticked, uncommitted changes in <files>). Continuing from step 3."*
5. Continue from the **first unticked box**. Never redo ticked steps.

## 7. PROGRESS.md (the live board)

`docs/task-plans/<task>/PROGRESS.md`:

```markdown
# Progress — <task>
Branch: <branch> · Snapshot: <sha> · Status: IN-PROGRESS | COMPLETE
Alias: <alias> · Gate: <AWAITING GO | GO date>
| ID | Title | Layer | Depends | Status | Done |
|----|-------|-------|---------|--------|------|
| T-01 | … | Backend | — | TODO | |

## T-01 · <title>
- [ ] <sub-task>
Acceptance: <checkable criteria>

## Run log
### T-01 — <date> — <engine>
Done: … · Checks: lint ✓ typecheck ✓ test ✓ · Notes for next agent: …
```

- Only the coordinator (Tech Lead / Lead) edits it. Tick each box **as soon as it's verified**, never in a batch at the end.
- The Lead sets `Gate: GO <date>` when the Go arrives as `USER_STEERING`.
- Once approved, the ticket list is locked: only statuses, ticks and run-log entries change. A scope change goes back to the user.
- Statuses: `TODO`, `IN-PROGRESS`, `BLOCKED (<why>)`, `DONE`, `SKIPPED` (deferred placeholders).

## 8. Lead Context Checkpointing & Rotation

As the Technical Lead supervises multi-ticket execution across phases, accumulated tool outputs, worker transcripts, and status checks inevitably bloat the coordinator's context window. To maintain peak reasoning quality and prevent memory saturation without losing state, the Lead rotates its context at clean execution boundaries (follow `context-engineering` for context cliff principles; this section defines the rotation handshake with the supervisor).

### When to Rotate (Threshold Triggers)
- **Phase Boundaries**: After all tickets in an execution phase (e.g. Phase 1) are complete and verified.
- **Cadence Threshold**: After completing and verifying **every 3–4 tickets**, even within a large phase.
- **NEVER Rotate Mid-Flight**: Never rotate while a child worker is actively editing code, running checks, or executing a ticket. Wait until the active ticket is marked `DONE`, its handoff verified, and the working tree is committed or cleanly stashed.

### The Checkpoint Procedure
Before rotation, the current Lead MUST:
1. Ensure the active ticket's checkboxes in `docs/task-plans/<task>/PROGRESS.md` are all ticked (`[x]`).
2. Mark the ticket status as `DONE` and flush the run-log entry with mandatory **Notes for next agent**.
3. Verify git status is committed or clean: no uncommitted code edits from finished tickets.
4. Send `ROTATE: <reason>` to your parent and end your turn. The supervisor runs `agentkit check-quality <task>` and rotates you when it passes and you and your workers are idle. Run it yourself first to pre-empt a refusal; `agentkit persist-steering <task> --text "<message>" [--from <sender>]` appends a steering message to `clarifications.md`/`steering.jsonl`. If it replies `SUPERVISOR: rotation refused: <reason>`, fix the cause (usually uncommitted work) and send `ROTATE:` again. Never run `agentkit rotate` or `agentkit failover` on yourself.

### Hard-Halt Fail-Safe
If a cold resume or restart fails (e.g., the Lead dies again after a restart, failed rotation or failover, corrupted plan file, unresolvable syntax error in `PROGRESS.md`, or the new Lead terminal fails to start):
1. **Never Silently Loop**: The supervisor sends `HARD-HALT: <reason>` to the PM, logs it, and never retries.
2. **Keeps running**: The supervisor keeps running (log and forward only) and does not exit, so the rest of the task tree and all on-disk state survive for inspection.
3. **Human or PM intervention** is required before proceeding.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The Herdr daemon is stopped or returned an error, so I'll just execute the developer/reviewer role myself" | Forbidden (Silent Role Substitution). If `hc` fails or reports `server stopped`, STOP immediately, report offline state to the user, and prompt them to run `herdr` or `hc server start`. |
| "The plan is clear enough, I don't need to wait for explicit 'go' approval" | Forbidden. Upfront "go" gate approval is mandatory before any implementation work. |
| "Tests were passing earlier or are simple, so I can claim they passed without running them" | Forbidden. Never claim a check ran unless executed. Report as passed, failed, or not run with real tool output evidence. |
| "I'll run `hc wait` or `git push` anyway despite permissions" | Enforced by permissions (T-07); a refusal means stop, not work around. |

## Red Flags

- Dispatch fails (e.g. `server stopped`, socket error, permissions) and the agent immediately starts modifying application code itself
- Modifying product code, schemas, or tickets before the user explicitly approved the plan with "go"
- Marking checks or handoff status as "passed" or "verified" without tool execution logs or evidence
- Attempting to bypass `hc wait` denials with shell loops, sleeps, or in-process subagents
- Pushing to remote or opening PRs without explicit confirmation

## Verification

Before declaring worker coordination or handoff complete, confirm:

- [ ] All workers were dispatched via Herdr (`hc run`); no in-process subagents were spawned
- [ ] If any `hc` dispatch failed or Herdr was offline, execution stopped and alerted the user instead of silently substituting roles
- [ ] Implementation work only began after explicit upfront user approval ("go")
- [ ] Every check reported as passed was actually executed with command output recorded in the handoff
- [ ] The Lead ended its turn after dispatch instead of polling or `hc wait`


