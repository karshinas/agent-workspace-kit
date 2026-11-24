# ADR-0001: Durable task-scoped supervisor state

## Status
Accepted

## Date
2026-11-23

Accepted: 2026-11-24

## Context

The `pm-supervisor-stall-notes` requirements address two linked failures: rotation cleanliness was checked at an enclosing workspace root instead of the task repositories, and steering could be submitted without proof that the waiting Lead received it. The supervisor is an AI CLI agent terminal (`sup-<alias>`, role `supervisor`), not a script; it already owns Lead lifecycle, relay and stall monitoring. Herdr `hc send` submission alone does not establish downstream receipt.

The design must preserve task isolation, keep pending steering recoverable from disk, refuse to infer clean/delivered/idle from failed reads, and avoid adding unrelated infrastructure. Requirements FR-01..FR-09 and BR-01..BR-05 are the source of these constraints.

## Decision

Keep orchestration in the AI supervisor and give it deterministic helpers for the parts that must not depend on model judgement:

- `scripts/persist_steering.py` (`agentkit persist-steering`) assigns `S-<n>` and appends to `clarifications.md` and `steering.jsonl` before the supervisor forwards steering.
- `scripts/check_quality.py` (`agentkit check-quality`) is the single definition of the pre-rotation gates and uses the boundary resolver.
- `resolve_task_boundary` / `clean_boundary` in `scripts/rotate_worker.py` resolve the task repositories or worktrees from `AGENTS.md` Project facts (imported by `check_quality.py` as `from rotate_worker import ...`); an unknown or unreadable boundary refuses rotation (no Repos row -> the target itself).

The delivery contract is prose in `core/skills/ai-agent-supervisor/SKILL.md` and `core/templates/supervisor.md`: PM sends `USER_STEERING` to the supervisor only; the supervisor persists it, sends `ACK S-n` to the PM and forwards to the live Lead of the same task; the Lead replies `ACK S-n` (120 s counted once the Lead is idle or done), one resend, then `sup-<alias>: NEEDS_USER: … not acknowledged`; a stalled Lead is probed at 300 s and escalated to the PM at 600 s. The PM treats steering as received only on `ACK S-n` and never promises a timed re-check without a showable scheduler.

Retry journaling, de-duplication and restart replay are not implemented in code (accepted risk R-a: timing is approximate and relies on the AI supervisor following its instructions).

## Alternatives Considered

### Check the supervisor's `--target` as one Git boundary

- Pros: Matches the pre-T-01 single-root check, `clean_boundary(target, task)`, and is simple.
- Cons: The target may be a workspace containing several application repositories or unrelated changes; it caused the observed false refusal. It does not handle a missing/unreadable boundary safely.
- Rejected: It cannot satisfy FR-01 or the task isolation requirement.

### Use Herdr terminal history as the steering record

- Pros: No task files or replay format are needed.
- Cons: Submission and receipt are not equivalent; history is not a task-owned recovery contract and cannot reliably rebuild pending state after rotation/restart.
- Rejected: It cannot satisfy FR-03..FR-05 and BR-04.

### Add a separate scheduler/service and external state store

- Pros: Monitoring could continue independently of one supervisor process; external state could coordinate multiple hosts.
- Cons: Adds deployment, persistence, and operational ownership with no current multi-host coordination requirement. It also does not remove the need for task identity and acknowledgements.
- Deferred: Revisit if delayed checks must outlive the supervisor or monitoring must coordinate across hosts.

## Consequences

- The task plan (`clarifications.md`, `steering.jsonl`, `supervisor.log`, `PROGRESS.md`) is the recovery source; a replacement supervisor or Lead cold-resumes from it.
- ACK, retry and stall behaviour is only as reliable as the AI supervisor's adherence to its prose contract; there is no code that proves a resend or stall notice happened.
- Boundary resolution is deterministic and shared by rotation and the quality gates; failed filesystem or Git reads refuse rather than report clean.
- Failed filesystem, Git and Herdr reads/writes remain pending or unknown and must produce actionable operational events, not success.
- Docs and the fake-`hc` tests must change together. No further product implementation is authorized by this proposal.

## Lessons learned

- Real `hc ls --json` rows carry no `labels`; filter with `hc --label` instead (T-06 first version always printed PASS).
- Gate 2 needed the same task boundary as rotation, or the workspace-root false positive stayed (T-08).
- The 120 s ACK clock must start only once the Lead is idle or done, not while it sits in a blocking `agentkit watch` (T-09 review).
- Successful rotation, failover and resend stay in `supervisor.log`; the PM hears failures only (D-5 = a).
- Steering, stall and ACK behaviour are prose contracts, not code (accepted risk R-a).

## Revisit when

- PM delayed checks must run when the supervisor is stopped.
- Multiple supervisors need cross-host coordination or shared ownership.
- Task plan files cannot provide reliable append/replay behavior.
- Herdr provides a durable acknowledged-delivery primitive that changes the message contract.
