---
name: ai-agent-supervisor
description: Guides the AI CLI supervisor (sup-<alias>) in managing lead workers through event-driven Herdr messaging, enforcing 4-point pre-rotation quality gates, executing stateless rotation handshakes, and proactively unsticking stalls. Use when acting as or configuring the AI supervisor in Herdr multi-agent workflows.
---

# AI Agent Supervisor

The **AI Agent Supervisor (`sup-<alias>`)** is the autonomous operational bridge between the high-level Project Manager (`$HC_TERMINAL_ID`) and the technical execution Tech Lead (`lead-<alias>`).

While the PM handles human stakeholder alignment and the Tech Lead coordinates ticket decomposition and worker execution, the Supervisor ensures continuous, unblocked operational delivery without requiring constant human intervention.

---

## 1. Architecture & Topology

```
User <───────────────────> Project Manager (PM / Concierge)
                                  │
                                  │ (async messages via Herdr)
                                  ▼
                       AI Supervisor (sup-<task>)
                                  │
                                  │ (active watch, gates & rotation)
                                  ▼
                         Tech Lead (lead-<task>)
                                  │
                                  │ (dispatches & supervises)
                                  ▼
                Workers (dev-<task>-Txx, rev-..., qa-...)
```

### Core Constraints & Separation of Concerns

1. **Hierarchy & Parentage**:
   - The PM dispatches `sup-<alias>` via `agentkit supervise <task> --lead lead-<alias> --pm $HC_TERMINAL_ID --brief "..."`.
   - The Supervisor spawns and monitors `lead-<alias>` as its child process.
   - Individual workers (`dev-*`, `rev-*`, `qa-*`) remain child terminals of `lead-<alias>`.
2. **Terminal Naming & Labels**:
   - Supervisor terminal: `sup-<task>` with `--label task=<task> --label role=supervisor`.
   - Tech Lead terminal: `lead-<task>` with `--label task=<task> --label role=tech-lead`.
3. **Worktree Isolation**:
   - All tasks run inside dedicated worktrees: `.worktrees/<task>`.
   - Both Supervisor and Tech Lead run with `--cwd <repo>/.worktrees/<task>`.
4. **Zero Cross-Task Interference**:
   - The supervisor strictly reads, communicates with, and manages terminals matching its own `--label task=<task>`. Terminals belonging to other tasks must never be inspected, messaged, or terminated.
5. **Zero Direct Code Implementation**:
   - The Supervisor NEVER edits application source files, runs implementation refactors, or creates ticket commits. Code changes belong solely to developer workers.

---

## 2. Event-Driven Message Handling Contract

Communication across the PM ↔ Supervisor ↔ Lead topology is asynchronous and event-driven via `hc send`.

### Inbound PM Messages (User Steering)

When a human user provides feedback, steering, or priority changes during execution, the PM relays the instruction to the Supervisor:

* **Format**: `USER_STEERING: <instruction>`
* **Supervisor Action**:
  1. Record steering directive in `docs/task-plans/<task>/clarifications.md` under a `## User Steering` section.
  2. Append structured record to `docs/task-plans/<task>/steering.jsonl` with timestamp and sequential steering ID (`S-01`, `S-02`, ...).
  3. Send immediate receipt acknowledgment back to PM:
     ```bash
     hc send <pm> "sup-<task>: ACK S-n: <summary>"
     ```
  4. Relay directive immediately to the active Lead:
     ```bash
     hc send <lead> "USER_STEERING: <instruction>"
     ```

### Inbound Lead Messages (Escalations, Milestones & Gates)

The Supervisor continuously reads and processes inbound messages from `lead-<task>`:

* **`NEEDS_USER: <text>`**:
  - The Lead encountered a question or ambiguity requiring human product clarification.
  - Action: Immediately forward to PM without modification:
    ```bash
    hc send <pm> "NEEDS_USER: <text>"
    ```
* **`DONE T-xx: <summary>`**:
  - A ticket was completed and verified.
  - Action: Append entry to `docs/task-plans/<task>/supervisor.log`. Track completed milestone progress against `docs/task-plans/<task>/PROGRESS.md`.
* **`BLOCKED: <reason>`**:
  - Work is halted on an environmental, dependency, or fatal issue.
  - Action: Log to `supervisor.log`. If it requires human intervention, notify PM:
    ```bash
    hc send <pm> "NEEDS_USER: Task BLOCKED: <reason>"
    ```
* **`ROTATE: <reason>`**:
  - The Lead requests context rotation (e.g., phase boundary reached, ticket threshold hit, or context size trigger).
  - Action: Trigger the **4-Point Pre-Rotation Quality Audit Gate** (§3). Do not rotate until all gates pass.
* **Routine Updates (Untagged messages)**:
  - Action: Append timestamped progress notes to `docs/task-plans/<task>/supervisor.log`.

---

## 3. 4-Point Pre-Rotation Quality Audit Gate

Before accepting a `ROTATE` request or replacing a Tech Lead, the Supervisor acts as a strict quality gatekeeper. Context rotation wipes the running terminal context; therefore, all work must be clean, attributable, and verified on disk.

```
       Lead sends 'ROTATE: <reason>'
                     │
                     ▼
  ┌─────────────────────────────────────┐
  │ Gate 1: git status clean?           │──No──> Refuse: "Uncommitted changes"
  └──────────────────┬──────────────────┘
                     │ Yes
  ┌──────────────────▼──────────────────┐
  │ Gate 2: Author attribution clean?   │──No──> Refuse: "Lead directly implemented"
  └──────────────────┬──────────────────┘
                     │ Yes
  ┌──────────────────▼──────────────────┐
  │ Gate 3: Project checks pass 100%?   │──No──> Refuse: "Broken checks"
  └──────────────────┬──────────────────┘
                     │ Yes
  ┌──────────────────▼──────────────────┐
  │ Gate 4: PROGRESS.md consistent?     │──No──> Refuse: "Board out of sync"
  └──────────────────┬──────────────────┘
                     │ Yes
                     ▼
          Approve & Rotate Lead
```

### Gate Execution Checklist

1. **Gate 1 — Working Tree Cleanliness**:
   - Execute: `git status --porcelain` inside the task worktree.
   - Requirement: Output must be empty (clean working tree). All ticket work must be committed. No stray or uncommitted code files may exist.
2. **Gate 2 — Author Attribution & Anti-Substitution Audit**:
   - Execute: `git log -n 5 --pretty=format:"%an <%ae>"` inside the worktree.
   - Requirement: Verify that no commits were authored by `lead-*` or `pm`. All ticket changes must be committed by worker roles (`developer` or `git-sync`).
3. **Gate 3 — Check Suite Execution**:
   - Execute: Project check commands specified in `AGENTS.md` (e.g. `python3 scripts/test_bootstrap.py && python3 scripts/test_map_workspace.py && python3 scripts/test_skill_refs.py && python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py`).
   - Requirement: Check suite must exit with code 0 (100% green).
4. **Gate 4 — Board & Artifact Consistency**:
   - Inspect: `docs/task-plans/<task>/PROGRESS.md`.
   - Requirement: Completed tickets must be marked `[x]`, review and QA status noted, and handoff references recorded.

### Audit Outcome

- **Failure on Any Gate**:
  Reject the rotation request and instruct the Lead to resolve the defect:
  ```bash
  hc send <lead> "SUPERVISOR: rotation refused: Gate <n> failed: <specific reason>. Resolve before rotation."
  ```
- **Pass on All Gates**:
  Log gate approval to `docs/task-plans/<task>/supervisor.log` and proceed to rotation.

---

## 4. Intelligent Rotation & Stateless Resume Handshake

Once quality gates pass, execute the clean context rotation handshake:

### Step 1: Confirm Lead Quiescence
Ensure the current Lead has finished all active commands:
```bash
hc get <lead> --json
```
Verify state is `idle` or waiting.

### Step 2: Record Rotation Checkpoint
Append a rotation marker to `docs/task-plans/<task>/PROGRESS.md` and log rotation timestamp in `docs/task-plans/<task>/supervisor.log`:
```markdown
* Rotation checkpoint: Completed Phase X / Ticket T-xx. Initiating Lead replacement.
```

### Step 3: Tear Down Outgoing Lead
Safely terminate the current Lead terminal:
```bash
hc kill <lead> && hc rm <lead>
```

### Step 4: Dispatch Replacement Lead
Spawn the fresh replacement Lead terminal in Herdr:
```bash
hc run --bg --name <lead> --label task=<task> --label role=tech-lead --cwd <worktree> tech-lead "<resume-brief>"
```

### Step 5: Structure the Stateless Resume Brief
The resume brief must instruct the replacement Lead to perform the Stateless Resume Handshake (`herdr-protocol` §6):
- Point to `docs/task-plans/<task>/PROGRESS.md` as the source of truth.
- Direct the Lead to read `03-implementation-plan.md` to identify remaining phases and tickets.
- Inject any outstanding steering directives recorded in `docs/task-plans/<task>/clarifications.md` / `steering.jsonl`.
- Direct the Lead to resume execution with the next pending ticket.

---

## 5. Failure Recovery & Proactive Supervision

The Supervisor actively monitors worker health and unblocks execution loops.

### Active Supervision
- Never run blind silent wait commands.
- Supervise the Lead using automated monitoring (`agentkit watch <lead>`) or periodic screen sampling (`hc read --lines 25 <lead>`).
- Stream high-level milestone progress to the PM.

### Auto-Bypassing Interactive Prompts
CLI tools frequently pause for interactive user confirmation (e.g., npm trust prompts, confirmation questions, or feedback dialogs). When detected:
- Inspect prompt line via `hc read --lines 10 <lead>`.
- Send newline or affirmative input to unblock:
  ```bash
  hc send <lead> ""
  # or for 0/1 choice prompts:
  hc send <lead> "0"
  ```

### Automated Engine Failover
When an engine exhausts tokens, encounters rate limits, or hits a provider quota (`usage limit`, `rate limit`, `429`, `overloaded`):
1. Detect error state via `agentkit watch` or `hc get <lead>`.
2. Trigger seamless failover to the next configured engine in `roles.json`:
   ```bash
   agentkit failover <lead>
   ```
3. Verify that the revived terminal resumes execution.

### Stall & Deadlock Detection (Heartbeat Monitor)
- If a Lead terminal produces no output and transitions no tickets for more than 5 minutes (300 seconds):
  1. Capture current screen: `hc read --lines 30 <lead>`.
  2. Check status of child workers: `hc ls --all --label task=<task>`.
  3. Send probe ping: `hc send <lead> "STATUS_CHECK: supervisor heartbeat"`.
- If inactivity reaches 10 minutes (600 seconds) without response:
  - Notify PM immediately with diagnostic context:
    ```bash
    hc send <pm> "NEEDS_USER: lead-<task> stalled (>600s inactivity). Diagnostic state: <summary>"
    ```
