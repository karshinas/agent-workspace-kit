# Progress — bootstrap-cli-engine-resolution

Status: COMPLETE

| ID | Title | Status | Done |
|----|-------|--------|------|
| T-01 | Resolve Herdr role template commands from available CLIs and roles.json | DONE | ✓ |

## Acceptance

- Detect available configured engine CLIs from their `bin` values.
- Resolve each role template command using its configured engine chain, model, effort, and flags.
- Preserve existing template behavior when no role config is available.
- `python3 scripts/test_bootstrap.py` passes.

## Run log

### T-01 — 2026-11-19

Done: Added engine detection and role-template command resolution in `scripts/bootstrap.py`; project `.agents/roles.json` is used when present, otherwise kit config is used. Checks: `python3 scripts/test_bootstrap.py` passed.
