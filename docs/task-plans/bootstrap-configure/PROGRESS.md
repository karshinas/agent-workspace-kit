# Progress — bootstrap-configure

Status: COMPLETE

| ID | Title | Status | Done |
|----|-------|--------|------|
| T-01 | Add interactive engine and model selection to bootstrap | DONE | ✓ |

## Acceptance

- `--configure` prompts for an engine and model for each role.
- The selected pair becomes the role's primary chain entry and other failover entries remain available.
- Config is saved to the target `.agents/roles.json` and is used for Herdr templates.
- `core/skills/agent-architect/SKILL.md` documents the option.
- `python3 scripts/test_bootstrap.py` passes.

## Run log

### T-01 — 2026-11-19

Done: Added `--configure`, role chain persistence, agent-architect usage documentation, and an integration check for engine/model selection and failover preservation. Checks: `python3 scripts/test_bootstrap.py` passed; `git diff --check` passed.
