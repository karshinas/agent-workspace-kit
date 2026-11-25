# Pacing, Queueing & Adaptive Autonomy (The Brake Pedal Protocol)

## Problem Statement
How Might We preserve the speed and hands-off delivery of autonomous multi-agent execution while eliminating terminal noise pollution and providing predictable, human-in-the-loop steering—without introducing tedious micro-interrogation fatigue?

---

## The Dilemma & Real Friction Points
1. **The Runaway Train Feeling:** When an agent team executes autonomously across 6 tickets, it spawns dev workers, amendment loops, reviewers, and commits at machine speed. To a human watching, it feels like losing control.
2. **Terminal Noise Pollution:** Multiple concurrent workers emitting raw `<hc from="...">` messages into the PM terminal creates visual chaos, interrupting reading and typing.
3. **The Anti-Pattern to Avoid (Micro-Interrogation Sludge):** Forcing the agent to stop after *every single ticket* turns an autonomous engineering team into an intern asking for permission every 2 minutes.

---

## Recommended Direction: The Balanced Pacing & Concierge Architecture

### 1. The Informant & Bridge Pattern (Dedicated User Concierge + Execution Buffer)
Instead of forcing the PM session to both talk to the human AND absorb a firehose of background worker traffic, we decouple the two roles:

```
[ User ]
   │  ▲
   │  │  (100% calm, instantly available, zero streaming noise)
   ▼  │
[ PM / Informant Concierge (User's Session) ]
   │
   │  (High-level directives, pause/resume, mid-flight steering)
   ▼
[ Tech Lead / Bridge (Background Herdr Terminal) ]
   │  ▲
   │  │  (Absorbs all raw worker events, reviews, tests, amendments)
   ▼  │
[ dev / reviewer / qa workers ]
```

- **The PM / Informant Concierge (Always Available for You):**
  - Runs in your active chat session.
  - **Never blocked** by long-running background commands or worker chatter.
  - Answers your questions instantly (*"What happened with T-02?"*, *"Show me the diff so far"*).
  - Takes feedback or missed requirements mid-flight (*"I forgot to mention: make all error codes uppercase"*), commits them to `docs/task-plans/<task>/clarifications.md`, and alerts the Bridge.
- **The Tech Lead / Bridge (Execution Buffer):**
  - Runs in a background Herdr terminal (`lead-<task>`).
  - Acts as the shock absorber: catches all `<hc from="...">` worker reports, runs the amendment loops, and coordinates the sequential ticket queue.
  - Only writes clean, high-level milestone entries to `PROGRESS.md`.

### 2. Strict Sequential Queue (`MAX_CONCURRENT_WORKERS = 1`)
- Within any active task, tickets are dequeued strictly **one at a time**:
  `[T-01 (ACTIVE)] ➔ [T-02 (QUEUED)] ➔ [T-03 (QUEUED)]`
- The Tech Lead never spawns multiple developers simultaneously on the same task.
- Per-ticket loop: `dev ➔ reviewer ➔ qa ➔ local commit`.
- **Why**: Eliminates branch race conditions, overlapping diffs, and terminal clutter while preserving autonomous speed.

### 3. Phase-Boundary Checkpoints (Chunked Autonomy)
- Tickets are grouped into logical, sequential phases (e.g., Phase 1: Foundation [T-01, T-02]; Phase 2: Core Engine [T-03, T-04]).
- Within an approved phase, workers execute rapidly and autonomously.
- **Hard-Stop at Phase Boundaries:** The Tech Lead pauses, presents a concise milestone summary diff to the PM, and waits for user confirmation before starting the next phase.

### 4. The "Brake Pedal" Protocol (Asynchronous Non-Destructive Pause)
- The user can type `hold` or `pause` in the PM terminal at any point during execution.
- **Non-Destructive Behavior:** The system does not abort, kill processes, or corrupt state. The Tech Lead allows the active ticket's current step (e.g., lint/test) to complete, commits cleanly to git, and parks the queue:
  > *"Queue parked after T-02. Working tree clean. Ready for your review or instructions."*
- Typing `resume` or `continue` releases the brake.

### 5. Quiet Digest Logging (Taming the Stream)
- Child workers (`dev`, `reviewer`, `qa`) run quietly in their background Herdr terminals, writing evidence to disk (`handoff-*.md`, `review-*.md`, `qa-*.md`).
- The Tech Lead emits a calm, formatted 1-line digest to the PM upon ticket completion instead of streaming raw, multiline stdout chunks into the chat.

### 6. Adaptive Pacing Dial (Configurable at "Go" Gate)
The user selects their preferred speed when approving the upfront proposal:
- **`go` / `go --phased` (Default):** Autonomous execution within each phase; mandatory checkpoint at phase boundaries.
- **`go --stepped`:** Stop and wait for confirmation after *every* ticket (full human-in-the-loop mode).
- **`go --turbo`:** Autonomous execution through all phases to convergence (nightly / headless runs).

---

## Key Assumptions to Validate
- [ ] **Assumption 1 (Phase Boundaries vs Ticket Boundaries):** Stopping every 2–3 tickets (at phase boundaries) provides enough control to catch architectural drift without causing babysitting fatigue.
  *Validation:* Run a 6-ticket feature under Phase-Boundary mode; measure human interruptions vs satisfaction.
- [ ] **Assumption 2 (Asynchronous Hold):** An agent monitoring its input stream can intercept a `hold` command within 1 turn and park cleanly without leaving dangling uncommitted changes.
  *Validation:* Test sending `hold` while a developer is compiling; verify clean stash/commit and graceful park.
- [ ] **Assumption 3 (Noise Reduction):** Restricting stdout streaming to ticket-level digests eliminates user disorientation in the PM chat.
  *Validation:* Compare terminal transcript readability between verbose streaming vs quiet digest mode.

---

## MVP Scope

### In Scope
- **`core/skills/herdr-protocol/SKILL.md`**:
  - Enforce `MAX_CONCURRENT_WORKERS = 1` per task.
  - Document the Phase-Boundary Checkpoint rule.
- **`core/skills/multi-agent-feature-development/SKILL.md`**:
  - Add the Adaptive Pacing options (`--phased`, `--stepped`, `--turbo`) to the Upfront "Go" Gate.
  - Specify the `hold` / `pause` command handling in the ticket loop.
- **`core/templates/pm.md` & `core/templates/tech-lead.md`**:
  - Instruct Tech Lead to emit calm single-line digests rather than verbose streaming chunks.

### Not Doing (and Why)
- **Mandatory single-ticket lockstep by default:** We do NOT force users to approve every single ticket by default. That destroys agent autonomy for large refactors. Stepped mode is opt-in via `--stepped`.
- **Arbitrary process SIGKILL on pause:** We do NOT kill worker processes immediately on `pause`. Mid-edit kills leave half-written files and broken git states. The pause cleanly finishes the active slice and parks.
