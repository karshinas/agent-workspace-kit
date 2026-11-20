# Lead Context Rotation & Ephemeral Multi-Channel Interviewer

## Problem Statement
How Might We eliminate coordinator context bloat and conversational interrogation fatigue, so that complex tasks kick off in a single turn and execute continuously across fresh, lightweight agent sessions without state loss?

---

## Recommended Direction
A decoupled, two-part orchestration enhancement:

1. **Autonomous Boundary-Based Lead Rotation**:
   - The Technical Lead executes tickets autonomously across phases.
   - At clean execution boundaries (end of each phase, or every 3–4 completed tickets), the Lead flushes its run log, updates `PROGRESS.md`, and self-checkpoints.
   - `agentkit rotate lead` terminates the bloated terminal and cold-resumes a fresh Lead process using the Stateless Resume Handshake.
   - **Fail-Safe Policy**: If cold resume fails, the system triggers a **Hard Halt to PM**, leaving the terminal intact and printing the exact diagnostic error rather than silently looping.

2. **Ephemeral Multi-Channel Interviewer Sidecar**:
   - The PM never conducts lengthy, multi-turn discovery in its own session.
   - For ambiguous tasks, PM launches an ephemeral `interviewer` worker.
   - **Multi-Channel Alerting**: When spawned, the interviewer notifies the user across desktop toast (`notify-send`), terminal focus in Herdr GUI, and Telegram / mobile push if configured.
   - The user answers directly in the interviewer's tab or mobile interface.
   - Distilled findings are committed to `docs/task-plans/<task>/clarifications.md`.
   - The interviewer terminal is cleanly killed; PM reads only the 200-token summary file, protecting PM context from bloat.

---

## Key Assumptions to Validate
- [ ] **Assumption 1**: A cold Lead agent can resume complex multi-file tickets using *only* `PROGRESS.md`, git diff, and ticket briefs without missing architectural context.  
  *Validation*: Run a 5-ticket synthetic task with forced rotation every 2 tickets; verify zero dropped requirements.
- [ ] **Assumption 2**: Offloading discovery to an ephemeral interviewer sidecar reduces PM session context growth by >80% during task kickoff.  
  *Validation*: Measure token consumption in PM session before and after a 10-turn interview.
- [ ] **Assumption 3**: Desktop toasts and Herdr terminal focus provide sufficient real-time signaling for users to engage with the sidecar.  
  *Validation*: Verify `notify-send` and Herdr tab focus fire reliably on worker start.

---

## MVP Scope

### In Scope
- **`core/templates/pm.md`**: Updated to mandate Structured Batch RFCs (sane defaults pre-filled) and single upfront "go" gate.
- **`core/templates/interviewer.md`**: Ephemeral interview role template running `interview-me` and writing exclusively to `docs/task-plans/<task>/clarifications.md`.
- **`core/templates/tech-lead.md` & `herdr-protocol`**: Lead rotation protocol at 3–4 ticket or phase boundaries.
- **`scripts/bootstrap.py`**:
  - `agentkit rotate <worker>` CLI subcommand.
  - Integration with `notify-send` and Herdr notification channels.
- **Hard-Halt Safety**: Error handling in `rotate` to halt, preserve terminal state, and alert PM if cold resume fails.

### Not Doing (and Why)
- **Arbitrary mid-ticket kill**: We do NOT rotate leads mid-ticket while a worker is editing code. Rotation happens strictly at verified ticket/phase boundaries when git working tree is clean to prevent merge conflicts or corrupted diffs.
- **Silent multi-engine retry loop**: We do NOT silently retry indefinitely if cold resume fails. A hard halt to PM with visible logs prevents masked bugs.
- **Eliminating the "go" gate**: We do NOT execute tasks without an upfront user review gate. The user must always see and understand the full plan before code changes begin.

---

## Open Questions
- None. Requirements, triggers, safety bounds, and notification channels are fully converged.
