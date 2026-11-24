# Constraints

Last reviewed: 2026-11-23 by BA for `pm-supervisor-stall-notes`.

This non-interactive analysis applies the project floor. Broader numeric quality gates require an owner decision and installed, demonstrated tooling; they are not invented here.

## Floor — always enforced

- Do not weaken this file, tests, or required checks to make a change pass.
- Do not add new suppression comments, skipped tests, unimplemented stubs, or secrets.
- Preserve task isolation: no cross-task terminal control, repository checks, or message delivery.
- Preserve the existing dirty-boundary safeguard; correct its target rather than bypassing it.
- A submitted message is not a delivered message: implementation must test acknowledgement, retry, and failure paths.

## Required project check

| Dimension | Rule | Checked by | Runs at |
|---|---|---|---|
| Regression | Zero failures | `python3 scripts/test_bootstrap.py && python3 scripts/test_map_workspace.py && python3 scripts/test_skill_refs.py && python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py` | Task end; before any commit |

## Task-specific verification

- Tests must cover FR-01 through FR-09, including error, unknown-status, empty, and authorization/scope paths in `requirements.md`.
- Tests must prove that unrelated workspace dirt does not block rotation while dirt in the resolved task boundary does.
- Tests must prove that missing Lead acknowledgement never appears as successful delivery.
- Tests must prove that a monitoring failure is visible rather than silently losing a promised re-check.

## Unset thresholds

Decided (GAP-03; D-1 kept the upstream stall timing): Lead steering ACK window 120 s (counted once the Lead is idle or done), 1 resend, stall probe at 300 s and PM `NEEDS_USER` stall notice at 600 s. These values are instructions to the AI supervisor in `core/skills/ai-agent-supervisor/SKILL.md` (§2, §5) and `core/templates/supervisor.md`, not code constants, and have not been measured against real Herdr latency. Before calling the feature complete, centralize these values and document the chosen rationale. De-duplication is one PM notice per episode (ends on a progress signal), not a number.

## Exceptions

None.
