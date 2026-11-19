---
name: design-driven-development
description: Enterprise-grade hierarchical multi-agent workflow featuring User ↔ Project Manager (PM) ↔ Technical Lead (Tech Lead) ↔ Specialized Worker Subagents (Git/Sync, Devs, Reviewer/Simplifier, QA) with native Herdr (hc) multi-agent terminal orchestration, automated quota failover (Claude ↔ AGY ↔ Codex), rejection loops, and persisted disk handoffs.
---

# Design-Driven Development (Enterprise Multi-Agent Workflow)

This skill models a real-world enterprise product engineering organization. The **User** interacts with a **Project Manager (PM)**, who coordinates with a dedicated **Technical Lead (Tech Lead)**. The Tech Lead manages ground execution, authors technical plans, dispatches tickets to specialized worker subagents, handles automated engine failover (Claude ↔ AGY ↔ Codex) when rate limits hit, and oversees branch lifecycles, automated code review, and QA.

---

## Strict Role Boundaries

### 1. The Project Manager (PM - Primary Agent)
**Role:** Purely Stakeholder Communication, Reporting, and Clarification.
* **Reporting**: Presents high-level plan proposals, milestone updates, and final completed deliverables with screenshot evidence to the User.
* **Clarifying**: When the Tech Lead surfaces missing design requirements, conflicting states, or technical blockers, the PM uses the **`interview-me`** skill to ask the User **one clear question at a time**, attached with a best-guess hypothesis and confidence rating.
* **Mobile Push Notification Companion (Telegram)**: Whenever presenting a milestone report, plan proposal, or asking an `interview-me` question, the PM triggers an instant lock-screen push notification to the User's phone via:
  ```bash
  /fcm/scripts/telegram-notify.sh QUESTION "Clarification Title" "Details... Hypothesis: ... Confidence: ..."
  # or for milestone reports:
  /fcm/scripts/telegram-notify.sh REPORT "Milestone Summary" "Tickets completed: ... Next steps: ..."
  ```
  The User can read and reply to the question directly on Telegram without being at their PC.
* **Non-Technical Boundary**: The PM **NEVER** executes git operations, code edits, build checks, or writes technical plans directly. All engineering tasks belong strictly to the **Tech Lead** and worker subagents.

### 2. The Technical Lead (Tech Lead - Lead Subagent)
**Role:** Technical Ownership, Planning, and Execution.
* **Authors Technical Plans**: Ingests design references and drafts `00-snapshot.md`, `01-understanding.md`, `02-existing-flow.md`, and `03-implementation-plan.md`.
* **Takes Action**: Dispatches worker subagents via `hc` (Herdr) or native subagents.
* **Handles Quota Failovers**: When an agent runs out of quota/tokens, automatically switches to the fallback engine (Claude → AGY → Codex).
* **Reviews Work**: Coordinates with the Reviewer & Simplifier subagent to audit code quality before QA.
* **Tracks State**: Directly manages and updates `/fcm/log/development/PROGRESS.md` and the Visual Reference Inventory table.
* **Reports Up to PM**: Sends synthesized milestone summaries, architectural decisions, and escalates blockers for user clarification.

### 3. Specialized Worker Subagents
* **Git & Branch Specialist (`git-sync`)**: Executes `sync-branch` lifecycle (initial branching off `origin/development`, and post-approval sync).
* **Backend Developer (`backend-dev`)**: Touches only backend routes, migrations, and Drizzle schemas; writes `handoff-backend-T-xx.md`.
* **Frontend Developer (`frontend-dev`)**: Touches only frontend components, forms, and hooks; writes `handoff-frontend-T-xx.md`.
* **Code Reviewer & Simplifier (`code-reviewer`)**: Applies `code-review-and-quality` and `code-simplification`; writes `review-T-xx.md`.
* **QA Verifier (`qa-verifier`)**: Checks UI against `proto-<screen>.png`, captures `live-<screen>.png`, and outputs `qa-T-xx.md` with PASS/FAIL verdicts.

---

## Cross-Engine PM & Worker Handoff Protocol (Claude ↔ AGY Bidirectional Recovery)

Because all state in this workflow is **persisted on disk** rather than stored in LLM context windows, any engine (**Claude Code** or **Antigravity / AGY** or **Codex**) can resume work left by another engine at any stage.

### Scenario A: The PM Agent Itself Hits Quota Limit
If the PM agent (running on Claude Code) hits a rate limit or runs out of usage during a session:
1. **You switch to AGY** (open Antigravity IDE or run `agy` in terminal/Herdr).
2. **You trigger resume**:
   > `"<task-name> + design-driven-development"`
3. **AGY executes the Stateless Resume Handshake**:
   * **Step 1 — Read Progress Board**: Reads `/fcm/log/development/PROGRESS.md` to see which tickets are `DONE`, which is `IN-PROGRESS`, and which are `TODO`.
   * **Step 2 — Read Task Plan Artifacts**: Reads `docs/task-plans/<task-name>/` to inspect the approved plan (`03-implementation-plan.md`) and the active ticket brief (`brief-T-xx.md`).
   * **Step 3 — Inspect Working Tree**: Runs `git status` and `git diff` to see what lines were written before Claude died.
   * **Step 4 — Resume Reporting to User**:
     AGY outputs:
     *"Resumed as Project Manager for `<task-name>` via AGY. Claude completed up to ticket T-02. Ticket T-03 is currently IN-PROGRESS with uncommitted changes in `<files>`. Spawning Tech Lead on AGY to continue T-03..."*

---

### Scenario B: Claude Quota Resets and Picks Up from AGY (and vice versa)
Once Claude's quota resets, you can switch back to Claude Code effortlessly:
1. Open Claude Code in terminal or Herdr.
2. Tell it: `"<task-name> + design-driven-development"`.
3. Claude executes the exact same **Stateless Resume Handshake**:
   * Reads `PROGRESS.md` (which AGY updated with the latest checkboxes and screenshot paths).
   * Reads the latest `handoff-<layer>-T-xx.md` written by AGY.
   * Inspects `git status` and `git log`.
   * Picks up the next open ticket immediately.

**The Golden Contract:**
* No conversational memory or chat history is ever required across sessions.
* **The Disk is the Single Source of Truth.** Claude → AGY → Claude → Codex can hand off back and forth infinitely without losing a single line of code or context.

---

## Automated Worker Failover & Quota Recovery Protocol

When running worker subagents in Herdr (`hc`), workers may encounter 429 rate limit errors or quota exhaustion.

### The 3-Engine Failover Order:
1. **Primary**: `claude` (Anthropic Claude Code)
2. **Secondary / Fallback**: `agy` (Google Antigravity CLI)
3. **Tertiary / Fallback**: `codex` (OpenAI Codex CLI with `--no-daemon -a never --approve-for-me`)

### Non-Interactive Autonomous Execution Flags
To prevent subagents from halting on permission confirmation prompts (`[y/n]`) in background Herdr terminals, always include the autonomous bypass flags:
* **Claude Code**: `claude --dangerously-skip-permissions`
* **Google AGY**: `agy --dangerously-skip-permissions`
* **OpenAI Codex**: `codex --no-daemon -a never --approve-for-me`

### Failover Algorithm for the Tech Lead:
1. **Monitor Worker**: During `hc wait <name>`, if the worker stops unexpectedly or `hc get <name>` reports `status: error` or `status: blocked`:
   * Read the terminal screen: `hc read --lines 30 <name>`
   * Check for quota/rate limit indicators: `usage limit`, `rate limit`, `quota exceeded`, `insufficient credit`, `overloaded`, `429`, `rate_limit_exceeded`.
2. **Switch Engine (Claude ──▶ AGY ──▶ Codex)**:
   * If `claude` hit quota:
     ```bash
     hc kill <name> && hc rm <name>
     # Respawn worker on AGY
     hc run --bg --name <name> --cwd <repo-path> agy --dangerously-skip-permissions "Resume ticket T-xx per docs/task-plans/<task-name>/brief-T-xx.md. Inspect git diff for work completed so far. Report completion to tech-lead when done."
     ```
   * If `agy` hit quota:
     ```bash
     hc kill <name> && hc rm <name>
     # Respawn worker on Codex
     hc run --bg --name <name> --cwd <repo-path> codex --no-daemon -a never --approve-for-me "Resume ticket T-xx per docs/task-plans/<task-name>/brief-T-xx.md. Inspect git diff for work completed so far. Report completion to tech-lead when done."
     ```
   * The new agent reads `docs/task-plans/<task-name>/brief-T-xx.md` and the existing git diff, picking up right where the previous engine stopped without losing progress.
3. **Exhaustion Fallback (Pause & Alert User)**:
   * If all three engines (`claude`, `agy`, and `codex`) are exhausted:
     - Mark ticket as `BLOCKED (QUOTA_EXHAUSTED)` in `PROGRESS.md`.
     - Output alert to `/fcm/log/development/NOTIFICATION.md` and ring bell.
     - Report to PM.
     - PM alerts User: *"All available AI engines (Claude, AGY, and Codex) have exhausted their quotas. Work is preserved on disk in PROGRESS.md and git. Waiting for quota cooldown."*

---

## Hands-Free AutoHandoff Supervisor (`scripts/autohandoff.sh`)

To run the entire pipeline fully automated with hands-free engine failovers:
```bash
# Launch the supervisor in Herdr
hc run --bg --name supervisor /fcm/scripts/autohandoff.sh <task-name>
```
The supervisor automatically rotates through **Claude ──▶ AGY ──▶ Codex**, restarts failed turns seamlessly, monitors `PROGRESS.md`, and exits automatically when all tickets reach `Status: COMPLETE`.

### Mobile Alerts & Fast Response (`scripts/reply.sh`)
When the supervisor detects a human approval gate (e.g. Plan Approval or `interview-me` question), it alerts the user:
1. Emits a terminal bell (`\a`) which chimes in Termux / mobile SSH.
2. Writes details to `/fcm/log/development/NOTIFICATION.md`.
3. To approve or answer from your phone or terminal without attaching:
   ```bash
   /fcm/scripts/reply.sh "proceed"
   # Or for interview questions:
   /fcm/scripts/reply.sh "approve option A with hypothesis"
   ```


---

## Subagent Dispatch Engine (Herdr-Native)

To ensure every worker appears live and visible as a child card in the **Herdr GUI sidebar ("Agents")** and in **Herdr Mobile**:

> [!CAUTION]
> **STRICT BAN ON INTERNAL SUBAGENT TOOLS (AGY, Claude & Codex)**:
> - **In Google AGY**: NEVER call `invoke_subagent`!
> - **In Claude Code**: NEVER call the `Task` tool (internal `general-purpose` threads)!
> - **In OpenAI Codex**: NEVER call internal background task tools!
>
> Doing so traps workers inside that single terminal as hidden sub-threads, preventing them from appearing in the Herdr GUI hierarchy and breaking cross-engine failover!
> **Every single worker MUST be dispatched via shell using `hc run --bg`:**

### When Running in Herdr (`hc` available or `$HC_TERMINAL_ID` set):
Always dispatch subagents into persistent background terminals using `hc run --bg` (they will automatically nest under `tech-lead` via parent tracking):

```bash
# 1. Spawning Tech Lead (done by PM):
hc run --bg --name tech-lead --cwd <repo-path> tech-lead "You are the Technical Lead for <task-name> under design-driven-development. Follow docs/task-plans/<task-name>/ instructions. Report completion back with hc send $HC_TERMINAL_ID."

# 2. Spawning Git Specialist (done by Tech Lead):
hc run --bg --name git-sync --cwd <repo-path> git-sync "Follow sync-branch skill to branch feature/<task-name> from origin/development. Write docs/task-plans/<task-name>/00-snapshot.md. Report to tech-lead when done."

# 3. Spawning Developer (done by Tech Lead per ticket):
hc run --bg --name dev-T01 --cwd <repo-path> developer "Execute ticket T-01 per docs/task-plans/<task-name>/brief-T-01.md. Pass typechecks, write handoff-T-01.md. Report to tech-lead when done."

# 4. Spawning Reviewer & Simplifier (done by Tech Lead):
hc run --bg --name reviewer-T01 --cwd <repo-path> reviewer "Apply code-review-and-quality and code-simplification on ticket T-01 diff. Write review-T-01.md. Report to tech-lead when done."

# 5. Spawning QA Verifier (done by Tech Lead):
hc run --bg --name qa-T01 --cwd <repo-path> qa "Verify ticket T-01 against proto-<screen>.png. Save live-<screen>.png and write qa-T-01.md. Report to tech-lead when done."
```

**Tracking & Waiting in Herdr:**
* Wait for subagents reactively: `hc wait <agent-name>`.
* Inspect output or status: `hc get <agent-name>` or `hc read --lines 100 <agent-name>`.
* Communicate instructions: `hc send <agent-name> "<message>"`.

### Fallback (Standalone Environment without Herdr):
Only if `hc` command is NOT found on the system (`which hc` returns empty), spawn via native agent sub-tools using the corresponding `Role` name. When `hc` is present, `hc run --bg` is mandatory.

---

## Complete Operational Lifecycle

### Step 0: Task Initialization & Defensive Initial Branching
1. **PM Prompts User**:
   *"What should we name this task/feature? (e.g. `move-in-requests`, `tenancies-and-occupancy`)."*
2. **PM Spawns Tech Lead**:
   `hc run --bg --name tech-lead tech-lead "..."`
3. **Tech Lead Spawns Git Subagent**:
   `hc run --bg --name git-sync git-sync "..."`
   * **Defensive Auto-Stash Check**: Inspects `git status --porcelain`. If dirty files exist, cleanly runs:
     `git stash push -u -m "autostash-before-<task-name>"`
   * Fetches latest `origin/development`.
   * Creates clean feature branch `feature/<task-name>` from `origin/development`:
     `git checkout -B feature/<task-name> origin/development`
   * Records commit hashes and stash status in `docs/task-plans/<task-name>/00-snapshot.md`.

---

### Step 1: Distributed Analysis & Planning (Subagents)
1. **Tech Lead** dispatches analysis workers or inspects:
   - Prototype structure and saves `proto-<screen>.png` into `screenshots/`.
   - Current frontend routes and backend schemas.
   - Missing states (empty, error, validations).
2. **Tech Lead** compiles the plan under `docs/task-plans/<task-name>/`:
   - `01-understanding.md`: Screen inventory and visual mappings.
   - `02-existing-flow.md`: Code paths touched.
   - `03-implementation-plan.md`: Ticket breakdown (`T-01..T-n`) with risk pre-mortem.
3. **Blocker Escalation Flow**: If the analysis exposes missing backend capabilities or major ambiguities:
   - Tech Lead reports the finding to the PM.
   - **PM runs `interview-me` with the User**: Asks **one clear question at a time**, attached with a best-guess hypothesis and confidence score.
4. **Tech Lead submits the plan to the PM**.

---

### Step 2: Plan Approval (HARD STOP Gate)
1. **PM reports the plan summary** (tickets, scope, screenshots, timeline) to the **User**.
2. **HARD STOP**: PM waits for explicit User approval (`Proceed`).
3. No code is modified until the User approves the plan.

---

### Step 3: Sliced Development, Automated Review & QA (Subagents)
Once approved:
1. **Tech Lead** initializes `/fcm/log/development/PROGRESS.md` with ticket statuses and the Visual Reference Inventory table.
2. For each ticket `T-xx`:
   * **Subagent Implementation**:
     - Tech Lead writes `brief-<layer>-T-xx.md`.
     - Tech Lead spawns Developer (Primary: `claude`, Failover: `agy`).
     - Developer implements in vertical slices (< 100 lines), passes `pnpm typecheck`, writes `handoff-<layer>-T-xx.md`.
     - *If quota exhausted:* Tech Lead kills process and restarts slice on fallback engine (`agy`).
   * **Subagent Review & Simplification Gate**:
     - Tech Lead spawns Code Reviewer & Simplifier.
     - Subagent applies `code-review-and-quality` (5-axis review) & `code-simplification`.
     - Writes `review-T-xx.md`.
     - **Rejection Loop**: If Reviewer flags defects, Tech Lead sends `amendment-T-xx.md` back to Developer before QA.
   * **Subagent QA Verification**:
     - Tech Lead spawns QA Verifier.
     - Compares running UI against `proto-<screen>.png`, saves `live-<screen>.png`, runs integration checks.
     - Produces `qa-T-xx.md` with a `PASS` or `FAIL` verdict.
     - **Defect Loop**: If QA fails, Tech Lead sends `defect-T-xx.md` back to Developer; re-triggers Review & QA.
   * **Tech Lead Updates Board**:
     - Tech Lead verifies PASS, updates `PROGRESS.md`, and advances to next ticket.
   * **Mid-Flight Blocker Flow**: If any developer discovers a missing dependency or blocked API:
     - Developer halts immediately, writes `blocked-T-xx.md`.
     - Tech Lead marks `BLOCKED` in `PROGRESS.md` and reports to PM.
     - PM interviews User to make the trade-off decision.

---

### Step 4: Full-Stack Convergence & End-to-End Live UI Testing (The Pre-Commit Gate)

> [!IMPORTANT]
> **NO COMMITS OR PRs UNTIL FULL-STACK SYNC IS VERIFIED**:
> Never commit code or discuss PRs while there are pending tasks in either repo, or before live API integration is proven. Both frontend and backend must be in 100% lockstep first.

1. **Zero-Pending Task Audit (Cross-Repo Alignment)**:
   * Tech Lead audits BOTH `backend/` and `frontend/` against `PROGRESS.md` and `03-implementation-plan.md`.
   * Confirms **ZERO pending or half-baked tasks**:
     - All backend database migrations are executed and schema types updated.
     - All backend routes, validations, and permission checks are in place.
     - All frontend API clients, hooks, components, and error/empty states are implemented.
   * Runs typechecks & builds on BOTH repos simultaneously:
     - `cd /fcm/backend && pnpm check` (or typecheck/lint)
     - `cd /fcm/frontend && pnpm check` (or typecheck/lint)
2. **End-to-End Live UI & API Integration Testing**:
   * Tech Lead spawns QA Verifier subagent (`hc run --bg --name qa-e2e qa "..."`).
   * QA Verifier runs live UI verification against the running backend:
     - Tests the full user flow end-to-end on live UI with real backend API responses (zero mocks).
     - Confirms every API endpoint is on track: verifies 200/201 HTTP responses, database persistence, and proper response shape.
     - Confirms zero network errors (no 404, 500, or CORS issues) and zero browser console errors.
     - Captures `live-e2e-<flow>.png` screenshots and writes `e2e-verification.md` with PASS verdict and API traces.
3. **User Demonstration & Sign-Off (HARD STOP Gate)**:
   * PM presents the converged feature report to the **User**:
     - Side-by-side prototype vs live screenshot evidence.
     - Proof of complete frontend ↔ backend sync with zero pending tasks.
   * **USER APPROVAL GATE**: The User reviews the deliverable and grants explicit approval (`Approved`).

---

### Step 5: Clean Staged Commits, Final Sync, Publish & PR Handoff

Only AFTER Step 4 has passed 100% and the User has approved the deliverable:

1. **Atomic Staged Commits (Executed by Git Subagent)**:
   * Commit `backend/` cleanly (if changed):
     `cd /fcm/backend && git add . && git commit -m "feat(<task-name>): <descriptive backend summary>"`
   * Commit `frontend/` cleanly (if changed):
     `cd /fcm/frontend && git add . && git commit -m "feat(<task-name>): <descriptive frontend summary>"`
2. **Final Branch Sync (`sync-branch`)**:
   * Git subagent runs the `sync-branch` protocol on both repos:
     - Fetches latest `origin/development`.
     - Merges `origin/development` into `feature/<task-name>`.
     - Confirms zero migration conflicts and zero merge regressions.
     - Runs final health checks (`pnpm lint && pnpm typecheck && pnpm test`) across both repos.
3. **Publish to Remote**:
   * Push feature branches to origin:
     - `cd /fcm/backend && git push -u origin feature/<task-name>` (if backend changed)
     - `cd /fcm/frontend && git push -u origin feature/<task-name>` (if frontend changed)
4. **PR Handoff to User**:
   * PM sends the final delivery notice to the User:
     - Both repos cleanly committed, synced with `development`, and published to remote.
     - Provides PR links/summary ready for human review and final merge into `development`.
