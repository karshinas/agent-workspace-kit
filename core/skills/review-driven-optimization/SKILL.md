---
name: review-driven-optimization
description: Multi-agent code review, simplification, and performance optimization workflow. PM ↔ Tech Lead ↔ Hybrid Reviewer Workers dispatched via Herdr (hc). Discovers module/submodule codebases (.tsx, .ts, schemas) using module-codebase-inventory, audits against Rule Book constraints, applies 5-axis quality, simplifies cognitive load, eliminates bottlenecks, and validates through strict convergence gates.
---

# Review-Driven Optimization (Enterprise Multi-Agent Review Workflow)

This workflow models an enterprise architecture and engineering organization dedicated to **auditing, code-reviewing, simplifying, and optimizing** existing modules or submodules (e.g. `people`, `people/block`, `people/members`, `properties`, `finance`).

It operates under the **User ↔ Project Manager (PM) ↔ Technical Lead (Tech Lead) ↔ Hybrid Worker Agents** organizational hierarchy, coordinated through Herdr (`hc`) with state persisted strictly on disk.

```
┌────────────────────────────────────────────────────────────────────────────────┐
│                   REVIEW-DRIVEN OPTIMIZATION HIERARCHY                         │
├────────────────────────────────────────────────────────────────────────────────┤
│                                     USER                                       │
│                                      ▲                                         │
│                                      │ (Interactive Sign-off & Reports)        │
│                                      ▼                                         │
│                          PROJECT MANAGER (PM)                                  │
│                                      ▲                                         │
│                                      │ (Handoffs & Consolidated Plan)          │
│                                      ▼                                         │
│                           TECHNICAL LEAD (Tech Lead)                           │
│     • Runs module-codebase-inventory (maps .tsx, .ts, DB schemas)              │
│     • Branches git checkout -b refactor/<target>                              │
│     • Partitions files into Hybrid Slices (Batches & Dedicated >300 lines)     │
│                                      ▲                                         │
│                 ┌────────────────────┼────────────────────┐                    │
│                 ▼                    ▼                    ▼                    │
│          reviewer-slice-1     reviewer-slice-2     reviewer-large-modal        │
│          (3-5 related files)  (Route pages)        (Dedicated for >300L)       │
│                                                                                │
│       ALL WORKERS DISPATCHED VIA HERDR (hc run --bg) — NO invoke_subagent      │
└────────────────────────────────────────────────────────────────────────────────┘
```

---

## Strict Role Boundaries

### 1. The Project Manager (PM — Primary Agent)
**Role:** Purely Stakeholder Communication, Clarifications, and Gate Approvals.
* **Non-Technical Boundary**: The PM **NEVER** runs git operations, code edits, or writes technical plans directly. All engineering tasks belong strictly to the Tech Lead and worker agents.
* **Plan Presentation**: Presents the Tech Lead's `consolidated-audit-plan.md` to the User with clear risk levels, simplification metrics (lines of code reduction, nested levels flattened), and performance targets.
* **Clarifications**: If design decisions or breaking changes arise during review, the PM asks the User **one clear question at a time** with a recommended answer.
* **Mobile Push Companion (Telegram Bot Integration)**:
  Just like `design-driven-development`, the PM utilizes `/fcm/scripts/telegram-notify.sh` to trigger instant lock-screen notifications to your phone:
  - **Plan Approval Required (End of Phase 1)**:
    ```bash
    /fcm/scripts/telegram-notify.sh APPROVAL "Audit Plan Ready for Sign-Off" "Target: <target>. Findings ready in docs/reviews/<target>/consolidated-audit-plan.md. Reply directly on Telegram to approve Phase 2 refactoring."
    ```
  - **Clarification / Design Trade-off**:
    ```bash
    /fcm/scripts/telegram-notify.sh QUESTION "Refactoring Question" "Details... Hypothesis: ... Confidence: ..."
    ```
  - **Refactoring Complete (End of Phase 2)**:
    ```bash
    /fcm/scripts/telegram-notify.sh MILESTONE "Refactoring Complete" "Target: <target>. All checks passed, nesting flattened, components extracted. Ready for PR review."
    ```
  The companion Telegram daemon (`/fcm/bot/index.js`) listens for your responses and routes your replies directly to `USER_RESPONSE.md` or Herdr so you can approve plans or answer questions right from your phone without being at your desk!

### 2. The Technical Lead (Tech Lead — Lead Subagent)
**Role:** Technical Ownership, Scoping, Worker Dispatch, and Quality Gates.
* **Step 1: Scoping via Codebase Inventory**: Runs `module-codebase-inventory` to discover all `.tsx`, `.ts`, API clients, hooks, backend routes, and database schemas:
  ```bash
  python3 /fcm/.agents/skills/module-codebase-inventory/scripts/inventory.py <target> --json
  ```
  Writes the discovered file tree to `docs/reviews/<target>/00-inventory.md`.
* **Step 2: Dedicated Refactor Branch**: Creates and switches to a dedicated branch off `development`:
  ```bash
  git checkout -b refactor/<target>
  ```
* **Step 3: Hybrid Partitioning**: Groups discovered files into hybrid review slices:
  - **Cohesive Batches**: Groups 3–5 related files (e.g. all Route pages in one slice; related modals + utils in another).
  - **Dedicated Slices**: Allocates a dedicated single-file worker for large or high-complexity components (>300 lines, e.g. `UnitFormModal.tsx`).
* **Step 4: Herdr Dispatch**: Spawns workers into Herdr (`hc run --bg`) and awaits completion with `hc wait`.
* **Step 5: Synthesis**: Aggregates worker outputs (`docs/reviews/<target>/review-slice-*.md`) into `docs/reviews/<target>/consolidated-audit-plan.md` and reports up to PM.
* **Step 6: Phase 2 Gate Execution**: Once the User signs off, orchestrates the worker refactoring phase, runs test suites, and executes staged commits.

### 3. Specialized Worker Agents (`reviewer-<slice>`)
**Role:** In-depth file audit, rulebook enforcement, and refactoring execution.
* Each worker is dispatched to Herdr with an assigned slice:
  ```bash
  hc run --bg --name reviewer-slice-01 reviewer "Run module-code-review on files listed in docs/reviews/<target>/brief-slice-01.md. Write findings to docs/reviews/<target>/review-slice-01.md. Report to tech-lead when done."
  ```
* **Phase 1 (Audit)**: Analyzes assigned files against the 4 pillars:
  1. **Rule Book Hard Gates** (`frontend/CLAUDE.md`, `backend/CLAUDE.md`, `AGENTS.md`)
  2. **Code Quality & Correctness** (Zod schemas, edge cases, error toasts, typing)
  3. **Code Simplification** (Guard clauses, cognitive load, nesting reduction)
  4. **Performance Optimization** (Re-render budget, N+1 query loops, pagination)
* **Phase 2 (Refactor & Fix)**: When Phase 2 is triggered, the worker applies the agreed simplifications, guard clauses, and component extractions, ensuring 100% behavior preservation.

---

## The Two-Phase Workflow Execution

### Phase 1: Deep Audit & Consolidated Plan (Interactive Gate)
1. **Tech Lead Scans**: Scans `<target>` (e.g. `people/block`). Outputs `docs/reviews/<target>/00-inventory.md`.
2. **Tech Lead Partitions & Dispatches**:
   - `slice-01` (Routes): `page.tsx`, `import/page.tsx`, `view/page.tsx`
   - `slice-02` (Components & Utils): `BlockSection.tsx`, `FloorRow.tsx`, `UnitCard.tsx`, `occupancy-utils.ts`
   - `slice-03` (Large Component): `UnitFormModal.tsx` (>500 lines — dedicated worker)
   - `slice-04` (Backend & DB): `routes/units/**`, `association-units.ts`, `unit-configurations.ts`
3. **Workers Audit**: Each worker writes its `review-slice-xx.md`.
4. **Tech Lead Synthesizes**: Compiles `docs/reviews/<target>/consolidated-audit-plan.md`.
5. **PM Reports to User (HARD STOP)**:
   - PM presents:
     - Rule Book Compliance status
     - Top simplification opportunities (files with deep nesting or large sizes)
     - Performance bottleneck risks
     - Proposed remediation steps
   - **The agent pauses and waits for User approval (`Approved` / `Proceed`) before touching any source code.**

---

### Phase 2: Refactoring, Simplification, and Verification
Upon explicit User sign-off:
1. **Worker Refactoring**: Workers apply simplifications:
   - Extract subcomponents from monolithic files (>300 lines).
   - Flatten nested conditionals (indent ≥4) using guard clauses and early returns.
   - Hoist static literals out of render; stabilize callbacks with `useCallback`/`useMemo` where needed.
   - Batch database queries in backend handlers to eliminate N+1 iteration.
2. **Pre-Commit Full-Stack Convergence Gate**:
   - Run type-check & lint:
     ```bash
     pnpm --filter <app> check
     ```
   - Run backend test suite:
     ```bash
     pnpm --filter admin-service test
     ```
   - Zero errors, zero dangling tasks, zero broken contracts.
3. **Staged Commits**:
   - Atomic commit on backend: `git commit -m "refactor(backend): optimize units and query batching"`
   - Atomic commit on frontend: `git commit -m "refactor(frontend): simplify UnitFormModal and flatten nesting"`
4. **PM Delivers Final Report**:
   - Summarizes lines reduced, nesting depth before/after, and passing test suites.

---

## Herdr Execution & Critical Rules

> [!CAUTION]
> **STRICT BAN ON `invoke_subagent`**:
> Under Herdr (`hc`), you must **NEVER** call the `invoke_subagent` tool. Calling it spawns invisible sub-threads that break the Herdr GUI, failover, and mobile tracking.
> 
> **MANDATORY PATTERN**:
> Always dispatch workers as external background terminals via `run_command`:
> ```bash
> hc run --bg --name reviewer-slice-01 reviewer "..."
> ```
> Wait reactively with `hc wait <name>`.
> Handoffs live strictly in `docs/reviews/<target>/`.
