---
name: design-driven-development
description: The multi-agent feature workflow. User ↔ PM ↔ Tech Lead ↔ Herdr workers (git-sync, developer, reviewer, qa). Understand → explore → plan as numbered tickets grouped into phases → HARD STOP for approval ("go" gate) → autonomous execution across phase tickets with lead context rotation at boundaries → full-stack convergence → user sign-off → commit, sync, PR. Resumable by any engine from disk. Use for any non-trivial feature or fix that spans files/layers or more than one session. For a small single-agent change use `implement`; for a Jira ticket use `jira-work`.
---

# Design-Driven Development

Load `herdr-protocol` first: dispatch, briefs, handoffs, failover and resume are defined there. Project values (base branch, check commands, apps, design reference) come from `AGENTS.md` → **Project facts**.

## Roles

| Role | Does | Never does |
|---|---|---|
| **PM** (user's session) | Talks to the user, presents plans and reports in batch RFC format, delegates deep discovery to `interviewer` sidecars, secures upfront "go" gate approval | Git, code, technical plans |
| **Tech Lead** (`tech-lead`) | Writes the plan, owns `PROGRESS.md`, dispatches and verifies workers, checkpoints and rotates context at boundaries, handles failover | Bulk implementation |
| **git-sync** | Branching and syncing via `sync-branch` | Product code |
| **developer** | One ticket brief, thin slices, checks after each slice | Files outside its scope |
| **reviewer** | `code-review-and-quality` + `code-simplification` on the ticket diff | New features |
| **qa** | Acceptance criteria + `verify-ui` against the design reference | Product code |

## Step 0 · Start

1. PM asks for a task slug (`move-in-requests`) and spawns the Tech Lead.
2. **Resuming?** If `docs/task-plans/<task>/PROGRESS.md` exists → run the resume handshake (`herdr-protocol` §6) and jump to Step 4.
3. Tech Lead spawns `git-sync` to create `feature/<task>` from the base branch (`sync-branch`, which stashes dirty work first), and record branch + SHA + stash ref in `00-snapshot.md`. All findings refer to this snapshot; if the branch moves during analysis, note which findings may be stale.

## Step 1 · Understand and explore

Write in `docs/task-plans/<task>/`:

- `01-understanding.md`: the requirement in your own words, objective, expected behaviour, inputs/outputs, validations, edge cases, acceptance criteria, assumptions. Every screen in scope mapped to its design reference; save `screenshots/proto-<screen>.png`. A screen missing from the design → say so; don't invent it.
- `02-existing-flow.md`: UI → hooks/API client → route → service → DB; reusable code; impact areas. Use `module-codebase-inventory` for a module-wide change.

For big tasks, run the code trace and the design walk as two parallel analysis workers, each writing a handoff.

**Ambiguity or missing capability** → Tech Lead reports it to the PM → PM delegates discovery to the ephemeral `interviewer` sidecar (or asks ONE targeted question if minor). Do not assume.

## Step 2 · Plan as tickets & execution phases

Write `03-implementation-plan.md` (use `planning-and-task-breakdown` for slicing):

1. Solution summary; existing vs. new vs. assumed; open questions.
2. DB changes (migrations: yes/no; name + approach); API contract (`api-contract.md`, path + request/response shape) **before** any parallel frontend/backend work.
3. Group tickets into structured, sequential **Phases** (e.g. Phase 1: Foundation & Schemas, Phase 2: Domain Services & APIs, Phase 3: Client & UI, Phase 4: Integration). Each ticket completable in one worker session (about one migration plus up to 5 files):

```markdown
## T-03 · <title>
Layer: Backend | Frontend | Both · Depends on: T-01 (or none)
- [ ] Backend: <task>
- [ ] Frontend: <task>
Acceptance: <checkable criteria>
Files: `path` — create / modify
```

Order: schema/migrations → services → routes + tests → API client → screens → e2e. Mark tickets that share no files and have the same dependency as parallel. Deferred items become `SKIPPED` placeholder tickets.

4. Risks + pre-mortem, rollback, expected files, which workers run.

## Step 3 · ⛔ Approval gate (Upfront "Go" Gate)

PM presents the Structured Batch Proposal (RFC format with pre-filled sane defaults, phases, screenshots, and risks) and **stops**. No application code until the user approves.

- "go", "approved", "go ahead", "proceed", "implement it" = approval.
- "analyse this", "plan it", "what would you do" = not approval.

On approval, the Tech Lead writes `PROGRESS.md` (`herdr-protocol` §7). The ticket list is now locked. Approval grants permission for autonomous execution of the approved phase tickets.

## Step 4 · Ticket loop & Phased Autonomous Execution

Pick the ticket: an `IN-PROGRESS` one (resume at its first unticked box), else the first `TODO` whose dependencies are all `DONE`. Mark it `IN-PROGRESS` before any work. None left in phase → proceed to next phase or Step 5. Only blocked tickets left → report to the PM.

### Phased Autonomous Execution
- **No Micro-Interrogations**: Within an approved phase, execution proceeds autonomously without stopping to ask permission between consecutive tickets.
- **Hard Stops**: Strictly reserved for:
  1. Upfront Plan Approval ("Go" Gate).
  2. Phase Completion / Milestone review (if explicitly requested by user).
  3. Final Convergence & Ship Gate (Step 5 & 6).

### Per-Ticket Loop:
1. **Build:** write `brief-T-xx.md` (the 7 items), spawn `developer` (one per layer for `Both`, in parallel, sharing the API contract). Tick each sub-task as soon as you verify it.
2. **Review:** spawn `reviewer` on the ticket diff → `review-T-xx.md`. Defects → `amendment-T-xx.md` back to the developer, then review again.
3. **QA:** spawn `qa` → `qa-T-xx.md` with PASS/FAIL (acceptance criteria, `live-<screen>.png` vs `proto-<screen>.png`, checks). FAIL → `defect-T-xx.md` → developer → review → QA again.
4. **Close:** mark `DONE`, append the run-log entry with **Notes for next agent** (mandatory), commit locally (`<type>(<scope>): <what>`, ticket ref in footer). Don't push.
5. **Blocked mid-flight** (missing API, wrong plan, a file differs from expected): the worker writes `blocked-T-xx.md`, the Tech Lead marks `BLOCKED (<why>)`, the PM asks the user. Never adjust scope silently.

### Lead Context Rotation at Boundaries:
At clean phase boundaries or after every 3–4 completed tickets, the Tech Lead checkpoints `PROGRESS.md`, verifies git working tree is committed, and rotates:
```bash
agentkit rotate tech-lead --task <task>
```
The cold Lead resumes cleanly from `PROGRESS.md` via the Stateless Resume Handshake with hard-halt safety.

## Step 5 · Convergence (gate before any push)

1. Audit every repo/app against the plan: zero pending tickets, migrations applied, routes + validations + permissions done, every UI state (loading, empty, error) done.
2. Run the full check commands in every app.
3. Spawn `qa` for end-to-end: real backend (no mocks), every endpoint returns the expected status and shape, data persists, zero console/network errors. Output: `e2e-verification.md` + `live-e2e-<flow>.png`.
4. Final validation: every worker that ran has a handoff; no unresolved `partial`/`blocked`; every verified finding cites evidence; inferred findings are labelled.
   - If `docs/codebase-map.md` shows **Needs review**, run the `agent-architect` refresh (Step R), which updates the affected Tier 2 skills and runs `--ack`.
5. ⛔ PM shows the user design vs. live screenshots and the check results, and waits for **"Approved"**.

## Step 6 · Ship (only after sign-off)

1. `git-sync`: squash or tidy local commits if the team wants; run `sync-branch` (merge the latest base branch, no migration conflicts, checks green).
2. Ask before pushing. Then `git push -u origin feature/<task>` per repo and open the PR to the base branch.
3. Set `PROGRESS.md` → `Status: COMPLETE — <date>`.
4. PM final report: **What was built** · **Files changed** (path — what — why) · **How it works** (UI → API → DB → UI) · **Decisions & trade-offs** · **Checks** (passed/failed/not run) · **Design deviations** · **Remaining work / risks** · PR links.

## Hard rules

- Never implement before plan approval; never push before sign-off.
- Never work on a ticket whose dependencies aren't `DONE`; never modify a `DONE` ticket (add a new one).
- Re-read prior handoffs instead of re-investigating.
- Keep the team proportionate to the task.
