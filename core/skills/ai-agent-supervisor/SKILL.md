---
name: ai-agent-supervisor
description: Guides the AI CLI supervisor (sup-<alias>) in managing lead workers through event-driven Herdr messaging, enforcing 4-point pre-rotation quality gates, executing stateless rotation handshakes, and proactively unsticking stalls. Use when acting as or configuring the AI supervisor in Herdr multi-agent workflows.
---

# AI Agent Supervisor

The **AI Agent Supervisor (`sup-<alias>`)** is the autonomous operational bridge between the high-level Project Manager (`$HC_TERMINAL_ID`) and the technical execution Tech Lead (`lead-<alias>`).

While the PM handles human stakeholder alignment and the Tech Lead coordinates ticket decomposition and worker execution, the Supervisor ensures continuous, unblocked operational delivery without requiring constant human intervention.

---

## 0. First Action on a Brief

1. Run `echo $HC_TERMINAL_ID` and `hc get <your sup-<alias> name> --json`. Confirm the address matches the `sup-<alias>` in the brief. If it does not, stop and report to the sender. Do not act as that supervisor.
2. Forward any `NEEDS_USER` already waiting from the Lead to the PM before anything else. Do not hold it for review or for the user.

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
  1. Persist it: `agentkit persist-steering <task> --text "<instruction>" --from <pm>`. It appends to `docs/task-plans/<task>/clarifications.md` under `## Steering Updates` and to `steering.jsonl` with a sequential ID (`S-01`, `S-02`, ...).
  2. Do not write those files by hand.
  3. Send immediate receipt acknowledgment back to PM:
     ```bash
     hc send <pm> "sup-<alias>: ACK S-n: <summary>"
     ```
  4. Relay directive immediately to the active Lead, only if `hc get <lead> --json` shows the Lead live AND `labels.task == <task>` (an unreadable or unknown result counts as not valid: do not forward, send `hc send <pm> "sup-<alias>: NEEDS_USER: steering S-n not delivered: Lead <lead> not live or wrong task"`; if you are rotating the Lead yourself, forward it to the new Lead once it is live instead of escalating):
     ```bash
     hc send <lead> "USER_STEERING [S-n]: <instruction>"
     ```
  5. Start the 120 s only once `hc get <lead> --json` shows `status.state` idle or done; while the Lead is working (a blocking call such as `agentkit watch`, up to 900 s) keep waiting. Then wait 120 s for `ACK S-n` from the Lead. No ACK: forward the same line once more. Still none after another 120 s: `hc send <pm> "sup-<alias>: NEEDS_USER: steering S-n not acknowledged by <lead>"`.

### Inbound Lead Messages (Escalations, Milestones & Gates)

The Supervisor continuously reads and processes inbound messages from `lead-<task>`:

* **`NEEDS_USER: <text>`**:
  - The Lead encountered a question or ambiguity requiring human product clarification.
  - Action: Immediately forward to PM without modification:
    ```bash
    hc send <pm> "sup-<alias>: NEEDS_USER: <text>"
    ```
* **`DONE T-xx …`** (untagged):
  - A ticket was completed and verified.
  - Action: Append entry to `docs/task-plans/<task>/supervisor.log`. Track completed milestone progress against `docs/task-plans/<task>/PROGRESS.md`, then send the PM a short milestone notice (`hc send <pm> "sup-<alias>: DONE T-xx: <summary>"`). The PM receives only: `ACK S-n`, ticket/phase milestone notices, `NEEDS_USER`, `HARD-HALT` and one `COMPLETE` line on exit (routine chatter stays in `supervisor.log`).
* **`BLOCKED: <reason>`**:
  - Work is halted on an environmental, dependency, or fatal issue.
  - Action: Log to `supervisor.log`. If it requires human intervention, notify PM:
    ```bash
    hc send <pm> "sup-<alias>: NEEDS_USER: Task BLOCKED: <reason>"
    ```
* **`ROTATE: <reason>`**:
  - The Lead requests context rotation (e.g., phase boundary reached, ticket threshold hit, or context size trigger).
  - Action: Trigger the **4-Point Pre-Rotation Quality Audit Gate** (§3). Do not rotate until all gates pass.
* **Completion** — when `docs/task-plans/<task>/PROGRESS.md` says `Status: COMPLETE` and the Lead is idle:
  - Action: send one line to the PM, log `COMPLETE <task>` to `supervisor.log`, then exit:
    ```bash
    hc send <pm> "COMPLETE: <task>"
    ```
* **`HARD-HALT: <reason>`** — raised by you when a rotation, failover or Lead restart fails, or the plan or `PROGRESS.md` is corrupt:
  - Action: `hc send <pm> "HARD-HALT: <reason>"`, log it to `supervisor.log`, never retry, and keep running (log and forward only) so the task tree and on-disk state survive. Human or PM intervention is required (`herdr-protocol` §8).
* **Routine Updates (Untagged messages)**:
  - Action: Append timestamped progress notes to `docs/task-plans/<task>/supervisor.log`.

---

## 3. 4-Point Pre-Rotation Quality Audit Gate

Before accepting a `ROTATE` request or replacing a Tech Lead, the Supervisor acts as a strict quality gatekeeper. Context rotation wipes the running terminal context; therefore, all work must be clean, attributable, and verified on disk.

Run `agentkit check-quality <task>` (`scripts/check_quality.py`, exit 0 = all pass; `--json` for details). It is the single definition of the gates:

1. **Gate 1 — Check suite:** the project check commands from `AGENTS.md` pass.
2. **Gate 2 — Clean tree:** the task worktree has no uncommitted changes (only `docs/task-plans/<task>/` is permitted).
3. **Gate 3 — Scope isolation:** on `feature/<task>` or in `.worktrees/<task>`, with no cross-task file modifications.
4. **Gate 4 — Commit hygiene:** commits follow Conventional Commits and none is authored by `lead-*` or `pm`.

### Audit Outcome

- **Failure on Any Gate**:
  Reject the rotation request and instruct the Lead to resolve the defect:
  ```bash
  hc send <lead> "SUPERVISOR: rotation refused: Gate <n> failed: <specific reason>. Resolve before rotation."
  ```
- **Pass on All Gates**:
  Log gate approval to `docs/task-plans/<task>/supervisor.log` and proceed to rotation.

---

## 3b. Start-up: Lead missing → cold resume

On start, check `hc get <lead> --json`. If the Lead is not live (for example after `hc kill sup-<alias>` and a restart of `agentkit supervise` without `--brief`), spawn it with a cold-resume brief (use the role's engine, model and effort from `.agents/roles.json`, as `agentkit rotate` does; same wording as `rotate_worker.resume_brief`: resume from `PROGRESS.md`, inspect `git diff`, report to the parent, honour the Gate line), parented to your own address, and log `RESTART <lead>` to `supervisor.log`. A second failure is a `HARD-HALT`.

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
Prefer `agentkit rotate <lead>`: it spawns with the role's engine, model and effort from `.agents/roles.json` instead of a bare `claude`.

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
- After any spawn, steering relay or probe, STAY inside `agentkit watch <lead>`. Never end your turn while `PROGRESS.md` has a ticket that is not `DONE`/`SKIPPED`.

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
- If a Lead terminal produces no output and transitions no tickets for more than 5 minutes (300 seconds; a Lead inside a blocking `agentkit watch` with a live worker is not stalled):
  1. Capture current screen: `hc read --lines 30 <lead>`.
  2. Check status of child workers: `hc ls --all --label task=<task>`.
  3. Send probe ping: `hc send <lead> "STATUS_CHECK: supervisor heartbeat"`.
- If the Lead's `status.state` is `done`/idle while tickets are open, send `STATUS_CHECK` immediately; an idle claude session has no timer, so do not wait for 300 s.
- Keep the 300 s / 600 s escalation for a Lead that stays silent after the probe.
- If inactivity reaches 10 minutes (600 seconds) without response:
  - Notify PM immediately with diagnostic context:
    ```bash
    hc send <pm> "sup-<alias>: NEEDS_USER: lead-<task> stalled (>600s inactivity). Diagnostic state: <summary>"
    ```
