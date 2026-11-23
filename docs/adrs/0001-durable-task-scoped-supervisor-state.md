# ADR-0001: Durable task-scoped supervisor state

## Status
Proposed

## Date
2026-11-23

## Context

The `pm-supervisor-stall-notes` requirements address two linked failures: rotation cleanliness was checked at an enclosing workspace root instead of the task repositories, and steering could be submitted without proof that the waiting Lead received it. The current supervisor is a Python process scoped to one task and already owns Lead lifecycle monitoring. Herdr `hc send` submission alone does not establish downstream receipt.

The design must preserve task isolation, recover pending steering after restart, refuse to infer clean/delivered/idle from failed reads, and avoid adding unrelated infrastructure. Requirements FR-01..FR-09 and BR-01..BR-05 are the source of these constraints.

## Decision

Keep task orchestration in the existing per-task Python supervisor. Resolve Git cleanliness against the configured task repositories/worktrees from project facts, not an assumed workspace root. Before forwarding PM steering, append a correlated event to the task plan's durable journal; track forwarding and require an explicit Lead acknowledgement before reporting receipt. Use the supervisor's tick loop for bounded retry and stall detection, with unknown I/O states surfaced as unknown/error.

The concrete journal schema, task path resolution rules, PM event deduplication, and delayed PM re-check mechanism remain design questions to close before implementation. In particular, this ADR does not establish that a running supervisor's future stall notice satisfies FR-07 if the PM promises a separate timed re-check.

## Alternatives Considered

### Check the supervisor's `--target` as one Git boundary

- Pros: Matches the current `clean_boundary(target, task)` interface and is simple.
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

- The task plan becomes the recovery source for pending steering and relevant event state.
- Message IDs, event ordering, deduplication, and replacement-Lead identity checks become protocol contracts.
- Boundary resolution must define its authoritative `AGENTS.md`, relative path base, worktree selection, and multi-repository behavior.
- Failed filesystem, Git, and Herdr reads/writes remain pending or unknown and must produce actionable operational events; they must not be interpreted as success.
- Existing protocol docs and fake-`hc` tests must be updated together. No product implementation is authorized by this proposal.

## Revisit when

- PM delayed checks must run when the supervisor is stopped.
- Multiple supervisors need cross-host coordination or shared ownership.
- Task plan files cannot provide reliable append/replay behavior.
- Herdr provides a durable acknowledged-delivery primitive that changes the message contract.
