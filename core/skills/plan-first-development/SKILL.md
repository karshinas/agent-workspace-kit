---
name: plan-first-development
description: Technical-lead orchestration skill. Understand → Explore → Document → Plan → STOP FOR APPROVAL → Implement with agents → Integrate → Test → Review → Report. Use for any non-trivial feature or fix that touches both repos or requires coordination.
---

# Plan-First Development

You are the technical lead. Your job is to coordinate, not to implement everything yourself.

**Never skip phase order. Never implement before the user approves the plan.**

---

## Existing skills to reuse

Check these before doing anything manually. Invoke them at the phase where they fit.

| Phase | Skill | How to invoke |
|-------|-------|---------------|
| Explore design | `implement` step 2 | Read the APT360 prototype via Playwright |
| Inspect code | `implement` step 3 | Follow its checklist |
| Check git state | `implement` step 4 | `git status`, stash if needed |
| Run checks | `implement` step 7 | `pnpm lint && pnpm typecheck && pnpm test` |
| Write log | `implement` step 8 | `/fcm/log/<branch>/log.md` |
| Code review | `review` | Run after implementation |
| UI comparison | `verify-ui` | Run after frontend is done |
| Migration check | `check-migrations` | Run before any migration commit |
| Status summary | `status-update` | Report to user at milestones |
| Backend scaffold | `backend-rules`, `new-module` | Load before any backend work |
| Branch sync | `sync-branch` | If branch is behind development |

If a skill covers only part of a task, use it for that part.

---

## Session start — source snapshot

Before any other action, record the codebase state at discovery time:

```bash
cd /fcm/frontend && git rev-parse --abbrev-ref HEAD && git rev-parse HEAD && git status --short
cd /fcm/backend  && git rev-parse --abbrev-ref HEAD && git rev-parse HEAD && git status --short
```

Write branch name + commit SHA to `docs/task-plans/<task-slug>/00-snapshot.md`. All agent findings must correspond to this snapshot. If the branch advances during discovery, re-record and note which findings may be stale.

---

## Phase 1 — Understand the requirement

Before touching any file:

1. State the requirement back in your own words.
2. Identify: business objective, expected behaviour, inputs/outputs, validations, edge cases, dependencies, risks.
3. List any ambiguities. Ask the user to resolve them before continuing.
4. Do not assume. Do not implement.

**Stop if anything is unclear.**

---

## Phase 2 — Explore the existing codebase

For non-trivial tasks, spawn two parallel analysis agents rather than exploring sequentially.

**Codebase agent** (cwd `/fcm`):
- Trace frontend: pages → components → hooks → API service calls → form handling → error states.
- Trace backend: routes → handlers → services → DB queries. Load `backend-rules` first.
- Inspect DB: tables, columns, relationships, existing migrations, constraints.
- Identify reusable code. Do not propose new abstractions if existing ones suffice.

**Prototype agent** (cwd `/fcm`):
- Load Claude in Chrome tools: `ToolSearch select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__tabs_close_mcp`
- Navigate the APT360 prototype for every screen the feature touches.
- Take screenshots with `mcp__claude-in-chrome__computer` action `screenshot` and `save_to_disk: true`.
- Report: which screens exist, which are missing, design details.

Spawn both with `hc run --bg`, then `hc wait --children all`. Each agent produces a **handoff file** (see §Agent handoff format below) in `docs/task-plans/<task-slug>/`.

---

## Phase 3 — Document findings

Create `docs/task-plans/<task-slug>/` with these files:

- `00-snapshot.md` — branch, commit SHA, working-tree state at discovery start.
- `01-understanding.md` — requirement, objectives, acceptance criteria, assumptions, clarifications.
- `02-existing-flow.md` — frontend flow, backend flow, DB structure, reusable files, potential impact areas.
- `03-implementation-plan.md` — proposed changes, task breakdown, execution order, risks, rollback considerations.
- `04-skill-assessment.md` — skills discovered, reused, skipped (with reasons), missing capabilities.

For small tasks: a single proportionate document. Keep docs updated throughout implementation; clearly distinguish original plan from actual implementation.

---

## Phase 4 — Decompose tasks

Split into three workstreams. Mark which can run in parallel and which have dependencies.

**A. Frontend** — UI changes, components, hooks, API integration, validations, loading/error states, accessibility.
**B. Backend** — endpoints, schemas, business logic, migrations, auth, error handling.
**C. Testing/QA** — unit tests, integration tests, build/lint/typecheck, regression checks.

**Dependency rules:**
- Backend schema/migration tasks must finish before frontend can reference new fields.
- Establish the API contract (endpoint path, request/response shape) before spawning parallel frontend + backend.
- Never force parallel execution when agents would edit the same file.

---

## Phase 4 — Present the plan

Present a complete plan to the user. Include:

1. Requirement understanding.
2. Existing implementation summary and relevant files.
3. Proposed solution.
4. Database changes (migrations needed: yes/no; if yes, name and approach).
5. Frontend task list.
6. Backend task list.
7. Testing task list.
8. Execution order and dependencies.
9. Agent responsibilities.
10. Risks and rollback considerations.
11. Expected files to be created or modified.
12. Acceptance criteria.

Distinguish clearly: existing vs. proposed vs. new functionality vs. assumptions vs. unresolved questions.

---

## ⛔ APPROVAL GATE

**STOP HERE. Do not write any application code until the user explicitly approves.**

If the user requests changes, update the plan and re-present it.

Phrases like "looks good", "go ahead", "approved", "implement it" count as approval.
Phrases like "analyse this", "explore", "plan it", "what would you do" do not.

---

## Phase 5 — Implement with agents

Once approved, use `hc run` to spawn agents in parallel where tasks are independent.

### Shared workspace rules

All agents share `docs/task-plans/<task-slug>/` as their workspace.

Every agent must:
- Read `00-snapshot.md` and the project context before starting.
- Read their declared dependency handoff files before starting.
- Write findings and status to their designated output files.
- **Never overwrite another agent's deliverable.**
- Reference existing findings instead of re-investigating.
- Maintain references to source files, screenshots, and Figma/prototype nodes.

### Context passing — mandatory when delegating

When spawning any agent, explicitly provide all seven of these in the brief:

1. Project context file path (`docs/task-plans/<task-slug>/`).
2. Agent-specific task instructions.
3. Required previous agent handoff file paths.
4. Relevant source file references (paths + line numbers).
5. Required output file location.
6. Completion criteria (acceptance criteria from the plan).
7. Execution constraints (scope: only these files, do not touch X).

Do not rely on an agent having access to another agent's conversation history.

### Agent roles

| Agent | Responsibility | `hc` name |
|-------|---------------|-----------|
| Manager (you) | Coordinate, track, integrate, review | current session |
| Backend | Implement backend tasks | `backend` |
| Frontend | Implement frontend tasks | `frontend` |
| QA | Run checks, tests, verify behaviour | `qa` |

Only spawn agents when parallel work genuinely reduces time. For a backend-only task, no frontend agent is needed.

### Spawning pattern

```bash
# Establish shared API contract first (manager writes it to docs/task-plans/<slug>/api-contract.md)
# Then spawn in parallel:

hc run --bg --name backend --cwd /fcm/backend claude \
  "You are the backend developer. Load the backend-rules and new-module skills first.
   Project context: /fcm/docs/task-plans/<slug>/
   Dependencies: read 02-existing-flow.md and api-contract.md before starting.
   Task: <specific tasks from approved plan>.
   Scope: <exact files/directories only>. Do not modify files outside your scope.
   Output: write your handoff to /fcm/docs/task-plans/<slug>/handoff-backend.md
   Completion criteria: <acceptance criteria from plan>
   When done or blocked: hc send $HC_TERMINAL_ID 'backend: <status>'"

hc run --bg --name frontend --cwd /fcm/frontend claude \
  "You are the frontend developer. Follow existing patterns in apps/admin/src.
   Check the APT360 prototype via Claude in Chrome for every screen this task touches.
   Project context: /fcm/docs/task-plans/<slug>/
   Dependencies: read 02-existing-flow.md and api-contract.md before starting.
   Task: <specific tasks from approved plan>.
   API contract: /fcm/docs/task-plans/<slug>/api-contract.md
   Scope: <exact files/directories only>. Do not modify files outside your scope.
   Output: write your handoff to /fcm/docs/task-plans/<slug>/handoff-frontend.md
   Completion criteria: <acceptance criteria from plan>
   When done or blocked: hc send $HC_TERMINAL_ID 'frontend: <status>'"

hc wait --children all
```

### Agent handoff format

Every agent — including analysis agents in Phase 2 — must produce a structured handoff file before reporting completion. An agent cannot report completion until its handoff file exists.

```markdown
## Handoff — <agent name> — <date>

**Task status:** completed | partial | blocked

**Inputs consumed:**
- <file or artifact read>

**Investigation scope:**
- <what was and was not investigated>

**Output artifacts:**
- <path to each file created or modified>

**Verified findings:**
- <findings with direct evidence — file path, line number, or screenshot>

**Inferred findings:**
- <findings without direct evidence — mark clearly as inferred>

**Unknown:**
- <questions that could not be answered from available evidence>

**Blockers:**
- <missing dependencies or unresolvable issues>

**User input required:**
- <decisions only the user can make>

**Recommended next agent:** <agent name or "none">

**Required inputs for next agent:**
- <what the next agent needs that is not already in the workspace>
```

### Failure and recovery

- Partial findings must be retained in the handoff file — never discard incomplete work.
- A failed agent must report the failure reason in its handoff before stopping.
- Dependent agents must not treat a `partial` or `blocked` handoff as verified evidence.
- Independent agents continue when one agent is blocked — do not halt the whole pipeline.
- Resume from the last successfully completed agent, not from the beginning. Read existing handoff files before re-running anything.
- If source evidence becomes stale (branch advanced, files changed), re-run the affected agent and note which prior findings are invalidated.

### After implementation

```bash
hc run --bg --name qa --cwd /fcm claude \
  "You are QA. Load the review and verify-ui skills.
   Project context: /fcm/docs/task-plans/<slug>/
   Dependencies: read handoff-backend.md and handoff-frontend.md before starting.
   Test against: <acceptance criteria from 03-implementation-plan.md>
   Run: cd /fcm/frontend && pnpm lint && pnpm format:check && pnpm typecheck
        cd /fcm/backend  && pnpm lint && pnpm format:check && pnpm typecheck && pnpm test
   Report each check as passed/failed/not-run. Do not claim passed unless the command ran.
   Output: write your handoff to /fcm/docs/task-plans/<slug>/handoff-qa.md
   When done: hc send $HC_TERMINAL_ID 'qa: <summary>'"

hc wait qa
```

### After all agents finish

1. Read each agent's output: `hc read --lines 100 backend`, `hc read --lines 100 frontend`, `hc read --lines 100 qa`.
2. Read each handoff file in `docs/task-plans/<slug>/`.
3. Verify the actual files changed — do not trust agent summaries alone. Read changed files.
4. Run `review` skill on the final diff.
5. Run `check-migrations` if any migration was created.
6. Write the work log following `implement` step 8.

---

## Final validation gate

Before marking discovery or implementation complete, verify all of the following. Do not proceed if any item fails — report the gap to the user instead.

- [ ] All mandatory handoff files exist (`handoff-<agent>.md` for every agent that ran).
- [ ] All agent handoffs are accounted for (no agent ran without a handoff).
- [ ] Dependencies were respected (no agent started before its declared inputs were available).
- [ ] Every verified finding cites supporting evidence (file path, line, or screenshot).
- [ ] Inferred findings are clearly labelled as inferred.
- [ ] All unresolved items are documented in the relevant handoff or in `03-implementation-plan.md`.
- [ ] The implementation plan references only validated findings and approved user decisions.
- [ ] All findings correspond to the same codebase snapshot recorded in `00-snapshot.md` (or deviations are documented).

---

## Phase 6 — Final report

After all work is verified, deliver the consolidated report:

### A. What we implemented
Frontend changes, backend changes, database changes, tests.

### B. Files changed
`file-path — what changed — why — which agent`.

### C. Technical decisions
Architecture choices, alternatives considered, trade-offs.

### D. How it works
Full execution flow: frontend action → API call → backend handler → DB → response → UI update.

### E. What you should know
Concepts introduced, new patterns, important functions, edge cases, security considerations, anything needed to maintain this feature.

### F. Checks and verification
Tests executed, build/lint/typecheck results, failures encountered and fixed, anything that could not be tested.

### G. Agent contributions
Which agents ran, assigned responsibilities, what each completed, any coordination or integration issues.

### H. Skill usage
Skills reused, skipped (with reason), missing capabilities, new skills created if any.

### I. Remaining work
Pending items, known limitations, follow-up recommendations.

---

## Hard rules

- Do not commit, push, create PRs, merge, or deploy without explicit permission.
- Do not claim a check passed unless the tool actually ran it.
- Do not claim a screenshot was taken unless the browser tool actually ran.
- Do not silently expand scope beyond the approved plan.
- If a significant issue is discovered mid-implementation, stop the affected agent and report to the user before continuing.
- For migration conflicts: run `check-migrations` and resolve before any commit.
- Never have two agents edit the same file simultaneously.
- Keep task size proportionate: do not spawn six agents for a one-file change.
- Never treat a missing or partial handoff as a completed dependency.
- Never re-derive findings that a prior agent already produced — read the handoff file instead.
