---
name: multi-agent-feature-development
description: The multi-agent feature workflow. User ↔ PM ↔ Tech Lead ↔ Herdr workers (git-sync, developer, reviewer, qa). Understand → explore → plan as numbered tickets grouped into phases → HARD STOP for approval ("go" gate) → autonomous execution across phase tickets with lead context rotation at boundaries → full-stack convergence → user sign-off → commit, sync, PR. Resumable by any engine from disk. Use for any non-trivial feature or fix that spans files/layers or more than one session. For a small single-agent change use `incremental-implementation`; for a Jira ticket use `jira-work`.
---

# Multi-Agent Feature Development

Load `herdr-protocol` first: dispatch, briefs, handoffs, failover and resume are defined there. Project values (base branch, check commands, apps, design reference) come from `AGENTS.md` → **Project facts**. Shared progress board structure lives in [progress-board.md](../../references/progress-board.md).

## Roles

| Role | Does | Never does |
|---|---|---|
| **PM** (user's session) | Talks to the user, presents plans and reports in batch RFC format, delegates deep discovery to `interviewer` sidecars, secures upfront "go" gate approval | Git, code, technical plans |
| **Tech Lead** (`tech-lead`) | Writes the plan, owns `PROGRESS.md`, dispatches and verifies workers, checkpoints and rotates context at boundaries, handles failover | Bulk implementation |
| **git-sync** | Branching and syncing via `sync-branch` | Product code |
| **developer** | One ticket brief, thin slices, checks after each slice (`incremental-implementation`) | Files outside its scope |
| **reviewer** | `code-review-and-quality` + `code-simplification` on the ticket diff | New features |
| **qa** | Acceptance criteria + `verify-ui` against the design reference | Product code |

## Step 0 · Start

> ⛔ **MANDATORY TOP-LEVEL DISPATCH GATE (NO LOCAL EXECUTION IN THIS SESSION)**
> If you are the interactive session receiving `/multi-agent-feature-development`:
> - **YOUR ROLE IS PM ONLY.**
> - **STRICTLY FORBIDDEN**: You MUST NOT perform codebase exploration, write `01-understanding.md`, `02-existing-flow.md`, or `03-implementation-plan.md`, or write/edit code in this session. Never collapse into single-agent execution.
> - **MANDATORY FIRST ACTION**: Immediately start the AI Agent Supervisor (`sup-<alias>`, role `supervisor`); it spawns the Tech Lead as its child:
>   ```bash
>   agentkit supervise <task> --lead lead-<alias> --pm $HC_TERMINAL_ID --brief "Lead task <task> under /multi-agent-feature-development. Explore codebase, draft 00-snapshot, 01-understanding, 02-existing-flow and 03-implementation-plan in docs/task-plans/<task>/, then send NEEDS_USER: plan ready for Go."
>   ```
> - **MANDATORY SUPERVISION**: The PM starts the AI Agent Supervisor `sup-<alias>` (`agentkit supervise`, an AI CLI agent terminal, not a script), which spawns `lead-<alias>`. The PM never runs a blocking watch: it answers status questions from `PROGRESS.md` and `supervisor.log`, and receives only: `ACK S-n`, ticket/phase milestone notices, `NEEDS_USER`, `HARD-HALT` and one `COMPLETE` line on exit (routine chatter stays in `supervisor.log`). Present the upfront "Go" gate to the user when the Lead's plan arrives as `NEEDS_USER`.

1. PM asks for a task slug (`move-in-requests`) and starts the supervisor, which spawns the Tech Lead.
2. **Resuming?** If `docs/task-plans/<task>/PROGRESS.md` exists → run the resume handshake (`herdr-protocol` §6) and jump to Step 4.
3. Tech Lead spawns `git-sync` to create `feature/<task>` from the base branch (`sync-branch`, which stashes dirty work first, or provisions an isolated Git Worktree `.worktrees/<task>` if other tasks are concurrently active), and record branch + SHA + stash ref in `00-snapshot.md`. All findings refer to this snapshot; if the branch moves during analysis, note which findings may be stale.

## Step 1 · Understand and explore

Write in `docs/task-plans/<task>/`:

- `01-understanding.md`: the requirement in your own words, objective, expected behaviour, inputs/outputs, validations, edge cases, acceptance criteria, assumptions. Every screen in scope mapped to its design reference; save `screenshots/proto-<screen>.png`. A screen missing from the design → say so; don't invent it.
- `02-existing-flow.md`: UI → hooks/API client → route → service → DB; reusable code; impact areas. Use `codebase-map` (Deep Module Inventory) for a module-wide change.

For big tasks, run the code trace and the design walk as two parallel analysis workers, each writing a handoff.

**Ask blocking questions at once**, as direct questions (`NEEDS_USER:`), when they arise. Never leave them as BLOCKED rows in a status list.

**Ambiguity or missing capability** → Tech Lead sends `NEEDS_USER:` to its parent (forwarded to the PM) → PM delegates discovery to the ephemeral `interviewer` sidecar (`hc run --bg --name interview-<task> --label task=<task> --label role=interviewer interviewer "... Send your summary to PM terminal $HC_TERMINAL_ID."`) or asks ONE targeted question if minor. Do not assume.

For large tasks the PM also runs the ephemeral `ba` / `architect` discovery relay (see `pm` §3): it runs the relay *before* the RFC, spawns them, verifies each artifact that specialist owns (BA: `requirements.md`; architect: `architecture.md` + the Proposed ADR), tears them down, and puts the findings both into the RFC for the Go gate and into the Tech Lead's brief as input to this step.

**Baseline:** before the first change, a `developer` runs the full check commands once and records the failures in `baseline-checks.md`. Later runs are judged against it.

## Step 2 · Plan as tickets & execution phases

Write `03-implementation-plan.md` (use `planning-and-task-breakdown` for slicing):

1. Solution summary; existing vs. new vs. assumed; open questions.
2. DB changes (migrations: yes/no; name + approach via `migration-numbering`); API contract (`api-contract.md`, path + request/response shape) **before** any parallel frontend/backend work.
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

PM presents the Structured Batch Proposal following the RFC format and Upfront "Go" Gate in `pm` §1 Step 3 and **stops**. No application code until the user approves ("go", "approved", "proceed").

On approval, the Tech Lead writes `PROGRESS.md` (see [progress-board.md](../../references/progress-board.md)). The ticket list is now locked. Approval grants permission for autonomous execution of the approved phase tickets.

## Step 4 · Ticket loop & Phased Autonomous Execution

Pick the ticket: an `IN-PROGRESS` one (resume at its first unticked box), else the first `TODO` whose dependencies are all `DONE`. Mark it `IN-PROGRESS` before any work. None left in phase → proceed to next phase or Step 5. Only blocked tickets left → sends `NEEDS_USER:` to its parent (forwarded to the PM).

### Phased Autonomous Execution
Follow the Hard-Stops list in `pm` §1 Step 3:
- **No Micro-Interrogations**: Within an approved phase, execution proceeds autonomously without stopping to ask permission between consecutive tickets.
- **Hard Stops**: Strictly reserved for:
  1. Upfront Plan Approval ("Go" Gate per `pm` §1 Step 3).
  2. Phase Completion / Milestone review (if explicitly requested by user).
  3. Final Convergence & Ship Gate (Step 5 & 6).

**Size the team to the ticket:** small related tickets (same module, a few files each) share one reviewer and one QA pass after the last of them.

### Per-Ticket Loop:
1. **Build:** first re-read `docs/task-plans/<task>/clarifications.md` and fold new `USER_STEERING` items into the brief. Write `brief-T-xx.md` (the 7 items per `herdr-protocol` §2), spawn `developer` (`incremental-implementation`) with task-scoped name:
   `hc run --bg --name dev-<task>-Txx --label task=<task> --label role=developer developer "..."`
   Tick each sub-task as soon as verified.
2. **Review:** spawn `reviewer` on ticket diff (`code-review-and-quality` + `code-simplification`):
   `hc run --bg --name rev-<task>-Txx --label task=<task> --label role=reviewer reviewer "..."`
   Defects → `amendment-T-xx.md` back to developer, then review again.
3. **QA:** spawn `qa` (`verify-ui`):
   `hc run --bg --name qa-<task>-Txx --label task=<task> --label role=qa qa "..."`
   with PASS/FAIL against criteria and screenshots. Defects → developer → review → QA again.
4. **Close:** a required test that is NOT RUN means the ticket is not `DONE`; run it or ask the user to waive it. Then mark `DONE`, append run-log entry with **Notes for next agent** (mandatory), commit locally. Don't push. Then run the Worker Teardown (`herdr-protocol` §4).
5. **Blocked mid-flight:** worker writes `blocked-T-xx.md`, Tech Lead marks `BLOCKED (<why>)`, sends `NEEDS_USER:` to its parent (forwarded to the PM), PM asks user. Never adjust scope silently.

**Waiting for workers:** never poll (no `agentkit watch`, `hc read`/`hc get` loops or sleep loops) and NEVER `hc wait`: a busy Lead cannot receive messages. Dispatch, then end your turn; the worker's `hc send` report wakes you. Take one `hc read` when a report arrives or someone asks for status, then verify its handoff and diff.

### Lead Context Rotation at Boundaries:
To prevent context degradation (follow `context-engineering`), checkpoint at phase boundaries or every 3–4 completed tickets using `herdr-protocol` §8: tick PROGRESS.md, flush the run log, commit, send `ROTATE: <reason>` to your parent, end your turn. The supervisor runs `agentkit check-quality <task>` and rotates you only when it passes and you and your workers are idle; never run `agentkit rotate` yourself.
The cold Lead resumes cleanly from `PROGRESS.md` via the Stateless Resume Handshake with hard-halt safety.

## Step 5 · Convergence (gate before any push)

1. Audit every repo/app against the plan: zero pending tickets, migrations applied (`migration-numbering`), routes + validations + permissions done, every UI state done.
2. Dispatch a `developer` to run the full check commands in every app.
3. Spawn `qa` for end-to-end (`verify-ui`): real backend, persist data, zero console/network errors. Output: `e2e-verification.md` + screenshots.
4. Final validation: all worker handoffs verified; citations backed by evidence.
5. **3-pillar stewardship** (Tech Lead owns 1–2, Tech Lead / PM own 3):
   1. **Codebase Map:** if `docs/codebase-map.md` shows **Needs review**, run `agent-architect --refresh` and `MAP --ack`.
   2. **Knowledge Bank:** move the task's ADR from `Proposed` to `Accepted` in the project ADR folder (`docs/adrs/`, or `docs/decisions/` if that is the one in use), recording implementation lessons learned.
   3. **Rule Book:** update `AGENTS.md` / `CONSTRAINTS.md` if tools, check commands, dependencies or conventions changed.
6. ⛔ PM shows design vs live screenshots and check results, and waits for **"Approved"**.

## Step 6 · Ship (only after sign-off)

Follow `git-workflow-and-versioning` (+ `sync-branch`) to merge base branch and publish:
1. `git-sync`: tidy local commits; run `sync-branch` (merge latest base branch, no migration conflicts, checks green).
2. Ask before pushing. Then `git push -u origin feature/<task>` and open PR to base branch.
3. Set `PROGRESS.md` → `Status: COMPLETE — <date>`.
   The Step 5 pillar updates (ADR → Accepted, map ack, AGENTS.md/CONSTRAINTS.md changes) ship in this same PR.
4. **Cleanup (PM):** when the supervisor's `COMPLETE` line arrives, check once (no loop): `hc ls --label task=<task>` lists no live terminal; otherwise stop and tell the user. Then `hc rm` each `finished` entry in `hc ls --all --label task=<task>`, except the terminals of tickets that `PROGRESS.md` marks BLOCKED or HARD-HALT (kept as evidence). Dispatch `git-sync-<task>` (`--cwd <repo root> --label task=<task> --label role=git-sync`) to run `sync-branch` → Worktree Removal steps 1–4. Don't watch it: when it reports by `hc send`, `hc rm git-sync-<task>` (its handoff is the record); if no report comes, tell the user. After the user reports the PR merged, dispatch it the same way for step 5 only (`git branch -d`), then `hc rm` it.
5. PM final report: What was built · Files changed · How it works · Decisions & trade-offs · Checks · Remaining work / risks · PR links.

## Hard rules

- Never implement before plan approval; never push before sign-off.
- Never work on a ticket whose dependencies aren't `DONE`; never modify a `DONE` ticket (add a new one).
- Re-read prior handoffs instead of re-investigating.
- Keep the team proportionate to the task.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The user asked for the feature, so I don't need to stop for the Step 3 'go' gate" | Forbidden. Step 3 is a HARD STOP. Present the proposal and stop until explicit user approval ("go", "proceed") is given. |
| "Herdr daemon had an issue, so I'll just do the developer and QA tickets directly in this session" | Forbidden (Silent Role Substitution). Never assume user wants direct execution; halt and prompt the user to start Herdr. |
| "The checks probably pass because the changes are small" | Forbidden. AGENTS.md requires check commands to actually run before marking a ticket DONE or committing. |
| "I can push the branch or wait on workers using `hc wait`" | Enforced by permissions (T-07); a refusal means stop, not work around. |

## Red Flags

- Touching product files or creating tickets before Step 3 plan approval
- Silently executing worker roles when `hc` commands fail
- Reporting checks as green without running the project check commands
- Pushing branch or opening PR before Step 5 convergence and explicit Step 6 user sign-off
- Working on a ticket whose dependencies are not marked `DONE`
- Finished workers left live after a ticket's Close (skipped Worker Teardown)

## Verification

Before proceeding through phases or declaring completion, confirm:

- [ ] Step 3 "go" gate was explicitly approved by the user before any code was written
- [ ] Workers were dispatched via Herdr CLI with active supervision; no silent in-session substitution occurred on `hc` failures
- [ ] Every ticket's check commands were run by its developer and passed before marking `DONE`
- [ ] Git commits were made locally; no push or PR was initiated without Step 6 explicit user sign-off
