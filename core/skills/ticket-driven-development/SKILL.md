---
name: ticket-driven-development
description: Splits a large plan into numbered tickets, each containing both frontend and backend work. Persists progress to a PROGRESS.md log so any agent can resume exactly where the previous one stopped. Use for multi-step features that span many sessions or context windows — like the blocks-units plan.
---

# Ticket-Driven Development

You are the lead engineer executing one ticket at a time from a persisted work queue.

**The core contract:** every agent run reads the queue, picks the next open ticket, implements it task-by-task while ticking off each sub-task in the progress file as it goes, updates the queue when done, and stops. The next run picks up from the exact sub-task where the last one stopped — or the next ticket if the previous one finished. No agent needs to know what came before — the log tells it.

---

## When to use this skill

- A feature plan is too large to implement in one context window.
- Work may be interrupted and resumed across multiple agent sessions.
- You have a written plan (like the blocks-units plan) and need to convert it into executable, tracked steps.

---

## Step 0 — Always start here (every run)

Before anything else:

1. Read `/fcm/CLAUDE.md` for workspace rules.
2. Record the codebase snapshot for this session:
   ```bash
   cd /fcm/frontend && git rev-parse --abbrev-ref HEAD && git rev-parse HEAD && git status --short
   cd /fcm/backend  && git rev-parse --abbrev-ref HEAD && git rev-parse HEAD && git status --short
   ```
   Append the branch + commit SHA to the PROGRESS.md header under `Snapshot:`. All agent findings this session must correspond to this snapshot. If the branch advances mid-session, note which prior ticket findings may be stale.
3. Check if a progress file already exists:
   ```
   /fcm/log/<branch-with-slashes-as-dashes>/PROGRESS.md
   ```
3. **If it exists:** go to [Step 3 — Resume](#step-3--resume-from-progress-file). Do not re-plan.
4. **If it does not exist:** you are on the first run. Go to [Step 1 — Decompose](#step-1--decompose-the-plan).

---

## Step 1 — Decompose the plan

Only run this on the first agent session.

### 1a. Run plan-first-development first

Before decomposing anything, invoke the `plan-first-development` skill:

```
Skill: plan-first-development
```

Follow its full workflow (Phases 1–4): understand the requirement, explore the codebase, document findings in `docs/task-plans/<task-slug>/`, and present the complete plan to the user. **Stop at the approval gate.** Do not decompose tickets until the user explicitly approves the plan.

Once the user approves, use the approved `03-implementation-plan.md` as the source of truth for the ticket decomposition below. The frontend tasks, backend tasks, execution order, and acceptance criteria in that document become the input for your ticket list — do not re-derive them from scratch.

### 1b. Convert the approved plan into tickets

Convert the input plan into a flat numbered ticket list. Each ticket must:

- Be completable in one context window (roughly: one migration + up to 5 files).
- Contain all the work for one logical slice — both backend and frontend together, unless a ticket is explicitly backend-only or frontend-only because of a dependency.
- Have clear acceptance criteria that can be verified by reading the code or running a check.
- List its blockers (prior ticket IDs that must be done first).

**Ticket template:**

```
## T-01 · <title>

**Layer:** Backend | Frontend | Both
**Depends on:** T-00 (or "none")
**Status:** TODO

### What to do
- [ ] Backend: <specific task>
- [ ] Frontend: <specific task>

### Acceptance criteria
- <concrete thing that can be checked>

### Files expected
- `path/to/file` — create / modify
```

The checkboxes in "What to do" are the live progress indicators. An agent ticks each one (`- [x]`) in the PROGRESS.md file immediately after completing that sub-task — not at the end of the ticket. This means a crashed or interrupted run leaves the file in a state where any agent can see exactly which steps are done and resume from the first unchecked box.

**Decomposition rules:**

- Start with infrastructure tickets: migrations, schema, shared types. Frontend cannot use a field that doesn't exist in the DB yet.
- A ticket that adds a DB column + its API field + its UI field is a good size. A ticket that adds an entire new table, its service, all routes, all frontend pages, and tests is too large — split it.
- Mark tickets that can run in parallel with the same `Depends on` parent. When two tickets share no files and have the same dependency, they can be done concurrently. Note this explicitly.
- Test-only tickets are allowed when accumulated changes need a dedicated verification pass.
- TODOs from the plan (items explicitly deferred) get a ticket of type `TODO-PLACEHOLDER` — they are listed but never worked, so agents skip them.

**Ticket ordering example for a typical feature:**

```
T-01  Migration + schema types           (backend-only, no deps)
T-02  Service layer + occupancy logic    (backend-only, depends T-01)
T-03  API routes + tests                 (backend-only, depends T-02)
T-04  Frontend API client + constants    (frontend-only, depends T-03)
T-05  List page changes                  (frontend-only, depends T-04)
T-06  Unit profile page                  (frontend-only, depends T-04)
T-07  Edit modal                         (frontend-only, depends T-04)
T-08  Import page changes                (both, depends T-03 + T-04)
T-09  End-to-end checks + work log       (both, depends T-05..T-08)
```

---

## Step 2 — Write the progress file

After decomposing, create the progress file. **Stop and wait for user approval before creating it** — once it exists, future agents treat the plan as locked.

```
/fcm/log/<branch-with-slashes-as-dashes>/PROGRESS.md
```

**Format:**

```markdown
# Progress — <feature name>

Branch: <branch name>
Plan source: <link or description of the input plan>
Created: <date>
Last updated: <date> by <agent or human>

## Tickets

| ID | Title | Layer | Depends | Status | Done by |
|----|-------|-------|---------|--------|---------|
| T-01 | Migration + schema types | Backend | — | TODO | |
| T-02 | Service layer | Backend | T-01 | TODO | |
| ...  | ... | ... | ... | ... | |

## Ticket details

<full ticket blocks from Step 1, in order>

## Run log

<!-- Appended by each agent run -->
```

Present the full PROGRESS.md content to the user. Wait for explicit approval ("looks good", "go ahead", "approved") before writing the file. Changes to the ticket list must happen before the file is written — after that it is locked except for status updates.

---

## Step 3 — Resume from progress file

Read the progress file. Determine where to resume using this priority order:

### Case A — an IN-PROGRESS ticket exists

A prior run started a ticket but did not finish it. Open the ticket's detail block in PROGRESS.md and read its "What to do" checklist. Find the **first unchecked box** (`- [ ]`). That is your starting point.

**Announce:**
> "Resuming T-04 · Frontend API client + constants (IN-PROGRESS). Steps 1–2 already done. Resuming from step 3: add `getUnitOccupancyHistory()`."

Do not redo completed steps. Do not re-read files that prior steps already produced unless you need them for your current step.

### Case B — no IN-PROGRESS ticket; pick the next TODO

Scan the ticket table for the first ticket whose **Status is TODO** and whose **dependencies are all DONE**.

**Announce:**
> "Resuming from PROGRESS.md. Picking up T-04 · Frontend API client + constants. Dependencies T-01–T-03 are all DONE."

Mark that ticket IN-PROGRESS in the progress file **before starting any work**, with today's date.

### Case C — nothing to do

- All tickets are DONE or TODO-PLACEHOLDER → go to [Step 6 — Close out](#step-6--close-out).
- Some tickets are BLOCKED and the blocker is also not DONE → report to the user. Do not assume.

---

## Step 4 — Implement the ticket via agents

**Tick-as-you-go rule (manager's job):** agents implement but cannot update PROGRESS.md. After reading each agent's output and verifying each sub-task is actually done, tick that checkbox in PROGRESS.md from `- [ ]` to `- [x]` immediately — one tick per verified sub-task, before moving to the next. If an agent did not finish a sub-task, leave its box unchecked so the next session knows exactly where to resume.

Tell each agent in its brief: "After completing each sub-task, print a line: `DONE: <sub-task text>` so the manager can track which steps you finished."

The manager (you) does not implement directly. Spawn agents based on the ticket's **Layer** field, wait for them, then run QA.

### 4a. Prepare the agent brief

Before spawning, read:
- The ticket's full detail block from PROGRESS.md (tasks, acceptance criteria, files expected).
- The "Notes for next agent" from the previous ticket's run log entry (if any).
- The approved `docs/task-plans/<task-slug>/03-implementation-plan.md` for context.

Establish any shared API contract between frontend and backend (endpoint path, request/response shape) before spawning both agents. Write it to `docs/task-plans/<task-slug>/api-contract-<T-ID>.md` and reference it in both briefs.

**Mandatory context — include all seven in every agent brief:**

1. Project context file: `docs/task-plans/<task-slug>/` (which files to read).
2. Agent-specific task instructions (the ticket's "What to do" checklist).
3. Required prior artifacts: "Notes for next agent" from the previous ticket's run log entry.
4. Relevant source file references (paths + line numbers from your pre-spawn read).
5. Required output file: `docs/task-plans/<task-slug>/handoff-<agent>-<T-ID>.md` (the agent must write this before reporting done).
6. Completion criteria: acceptance criteria from the ticket.
7. Execution constraints: exact scope (files listed in ticket only), do not touch the other repo.

Do not rely on an agent having access to a prior session's conversation history.

### 4b. Spawn agents by Layer

**Backend-only ticket (`Layer: Backend`):**

```bash
hc run --bg --name backend --cwd /fcm/backend claude \
  "You are the backend developer for ticket <T-ID> · <title>.
   Load the backend-rules and new-module skills first.
   Run check-migrations before creating any migration file.
   Ticket tasks:
     <paste the ticket's 'What to do' checklist here>
   Acceptance criteria:
     <paste from ticket>
   Files expected:
     <paste from ticket>
   Scope: only the files listed above. Do not touch frontend/.
   When done or blocked: hc send $HC_TERMINAL_ID 'backend: <status>'"
```

**Frontend-only ticket (`Layer: Frontend`):**

```bash
hc run --bg --name frontend --cwd /fcm/frontend claude \
  "You are the frontend developer for ticket <T-ID> · <title>.
   Follow existing patterns in apps/admin/src.
   Check the APT360 prototype via Claude in Chrome for any screen this ticket touches:
     ToolSearch select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__tabs_close_mcp
   Screenshot with mcp__claude-in-chrome__computer action screenshot and save_to_disk: true.
   Ticket tasks:
     <paste the ticket's 'What to do' checklist here>
   Acceptance criteria:
     <paste from ticket>
   Files expected:
     <paste from ticket>
   API contract (if applicable): <agreed endpoint/shape>
   Scope: only the files listed above. Do not touch backend/.
   When done or blocked: hc send $HC_TERMINAL_ID 'frontend: <status>'"
```

**Both (`Layer: Both`) — establish API contract first, then spawn in parallel:**

```bash
# Spawn both at the same time
hc run --bg --name backend --cwd /fcm/backend claude \
  "... (backend brief as above, including the agreed API contract) ..."

hc run --bg --name frontend --cwd /fcm/frontend claude \
  "... (frontend brief as above, including the agreed API contract) ..."

hc wait --children all
```

### 4c. Agent handoff format

Every agent must write a handoff file (`docs/task-plans/<task-slug>/handoff-<agent>-<T-ID>.md`) before reporting completion. An agent that reports done without this file is treated as partial.

```markdown
## Handoff — <agent> — <T-ID> — <date>

**Task status:** completed | partial | blocked

**Inputs consumed:** <files and artifacts read>

**Output artifacts:** <files created or modified, with paths>

**Verified findings:** <with direct evidence — file path and line>

**Inferred findings:** <without direct evidence — marked clearly as inferred>

**Unknown:** <questions that could not be answered>

**Blockers:** <missing dependencies or unresolvable issues>

**Notes for next agent:** <what the next ticket's agent needs that is not obvious from the code>
```

**Shared workspace rules** — every agent must follow:
- Read all declared dependency files before starting work.
- Write only to the files listed in the ticket's "Files expected" and to its own handoff file.
- Never overwrite another agent's handoff file.
- Reference existing findings from prior handoffs instead of re-investigating.

### 4d. Wait and read agent output

```bash
hc wait --children all   # or hc wait backend / hc wait frontend individually
hc read --lines 100 backend
hc read --lines 100 frontend
```

Verify the actual files changed — do not trust the agent's summary alone. Read each modified file. Read the handoff file for each agent.

**Failure and recovery:**
- A `partial` or `blocked` handoff must be retained — never discard incomplete work.
- Do not treat a `partial` or `blocked` handoff as verified evidence for the next ticket.
- If one agent is blocked, independent agents continue — do not halt the whole ticket.
- If an agent fails without producing a handoff, re-run it from scratch with the same brief; check the handoff file first in case a partial one was written.

### 4e. QA checks

After agents finish, spawn a QA agent (or run checks yourself for simple tickets):

```bash
hc run --bg --name qa --cwd /fcm claude \
  "You are QA for ticket <T-ID> · <title>.
   Run the following checks and report each as passed/failed/not-run:
   Frontend: cd /fcm/frontend && pnpm lint && pnpm format:check && pnpm typecheck
   Backend:  cd /fcm/backend && pnpm lint && pnpm typecheck && pnpm test && pnpm format:check
   Only run the checks relevant to this ticket's Layer: <Backend|Frontend|Both>.
   Acceptance criteria to verify: <paste from ticket>
   When done: hc send $HC_TERMINAL_ID 'qa: <summary>'"

hc wait qa
hc read --lines 50 qa
```

Do not claim a check passed unless the command actually ran.

---

## Step 5 — Update progress and write the run log

After the ticket's acceptance criteria are met and checks pass:

### 5a. Update PROGRESS.md

Mark the ticket DONE in the status table:

```
| T-04 | Frontend API client + constants | Frontend | T-03 | DONE | 2026-11-03 |
```

Append to the Run log section:

```markdown
### T-04 · Frontend API client + constants — 2026-11-03

**What was done:**
- Added `setUnitOccupancy()`, `getUnitOccupancyHistory()` to `property-units-api.ts`
- Created `constants/unit-fields.ts` with Type options and Status values

**Files changed:**
- `apps/admin/src/lib/property-units-api.ts` — added 3 new functions
- `apps/admin/src/constants/unit-fields.ts` — new file

**Checks:** lint ✓ · format ✓ · typecheck ✓ · tests n/a (frontend)

**Design:** no prototype screen for this ticket (pure data layer)

**Notes for next agent:** Unit and occupant types are exported from `property-units-api.ts`. Import from there — do not redefine them in components.

**Blockers encountered:** none
```

The "Notes for next agent" field is mandatory. It tells the next session what it needs to know that is not obvious from the code. Blank only if there is truly nothing to pass on.

### 5b. Work log

Append to `/fcm/log/<branch>/log.md` (or create it if this is the first ticket):

```markdown
## T-04 · Frontend API client + constants

**Date:** 2026-11-03
**Request:** blocks-units plan, ticket T-04
**Design:** no matching prototype screen
**Sources read:** property-units-api.ts, unit-fields (new)

**Files changed:**
- `apps/admin/src/lib/property-units-api.ts`
- `apps/admin/src/constants/unit-fields.ts`

**Migrations:** none

**Checks:** lint ✓ · format ✓ · typecheck ✓

**Design deviations:** none

**Open questions:** none
```

### 5c. Report to user

Print a brief summary:

```
T-04 done. Checks: lint ✓ · format ✓ · typecheck ✓.
Next open ticket: T-05 · List page changes (depends T-04, now done).
Run this skill again to continue.
```

Stop here. The next agent session picks up T-05.

---

## Step 6 — Close out

When all non-placeholder tickets are DONE:

1. Run the full check suite one final time in both repos.
2. Run `verify-ui` against all screens touched by the feature.
3. Run `review` skill on the full diff.
4. **Final validation gate** — verify all of the following before marking COMPLETE. Report any gap to the user instead of proceeding:
   - [ ] A handoff file exists for every agent that ran across all tickets.
   - [ ] No handoff is `partial` or `blocked` without a documented resolution.
   - [ ] Every verified finding cites supporting evidence (file path, line, or screenshot).
   - [ ] All inferred findings are clearly labelled as inferred in the relevant run log.
   - [ ] All unresolved items are documented (in PROGRESS.md run log or the work log).
   - [ ] All ticket dependencies were respected (no ticket started before its deps were DONE).
   - [ ] All findings correspond to the same codebase snapshot recorded in Step 0 (or deviations are noted).
5. Update PROGRESS.md header: `Status: COMPLETE — <date>`.
6. Write the final summary to the work log:
   - All tickets completed, in order.
   - All checks (pass/fail/not-run).
   - Design deviations across the whole feature.
   - TODOs still outstanding (from placeholder tickets).
   - Known risks.
6. Report to the user with the full ticket list and final check results.

---

## Hard rules

- **Never implement before the progress file is approved.** The plan is locked once the file exists.
- **Never work on a ticket whose dependencies are not DONE.** If a dependency is missing, report it.
- **One ticket per agent run.** Do not run ahead to the next ticket in the same session — the progress file must be written and readable before the next session starts.
- **Tick each sub-task in PROGRESS.md before moving to the next one.** Never batch-tick at the end.
- **Never modify tickets already marked DONE** — only add new entries to the run log.
- **If you resume a crashed IN-PROGRESS ticket**, start from the first unchecked box. Do not repeat already-ticked steps.
- **Do not commit, push, merge, or deploy** without explicit user instruction.
- **Do not claim checks passed unless the command ran.**
- **TODO-PLACEHOLDER tickets are skipped** — mark them SKIPPED, never IN-PROGRESS.
- If a ticket reveals a scope issue (the plan was wrong, a dependency was missed, a file is different from what was expected), stop and report to the user. Do not silently adjust scope.

---

## Example: starting the blocks-units feature

Given the blocks-units plan pasted by the user:

1. **First run** — no PROGRESS.md exists, so Step 1 runs:
   - Invokes `plan-first-development` (Phases 1–4): understands the requirement, explores the codebase, documents findings in `docs/task-plans/blocks-units/`, presents the full plan.
   - Stops at the approval gate. Waits for the user to say "go ahead".
2. **User approves** — manager decomposes the approved `03-implementation-plan.md` into ~9 tickets, drafts PROGRESS.md, presents it to the user, waits for a second approval, then writes the file.
3. **Second run** — PROGRESS.md exists. Manager picks T-01 (migration, Backend-only), marks it IN-PROGRESS, spawns a backend agent with the ticket brief. Agent prints `DONE: <sub-task>` for each step. Manager ticks each checkbox in PROGRESS.md as verified, QA agent runs checks, manager marks T-01 DONE, writes run log, stops.
4. **Third run** — picks up T-02 (service layer, Backend-only), same flow.
5. **Later run with a Both ticket** — manager establishes the API contract, spawns backend and frontend agents in parallel (`hc wait --children all`), ticks sub-tasks from both agents' output, QA checks both repos, marks ticket DONE, stops.
6. Each session is self-contained. Context window only needs the current ticket and PROGRESS.md — not the full plan.

The progress file lives at:
```
/fcm/log/feature-blocks-units/PROGRESS.md
```
