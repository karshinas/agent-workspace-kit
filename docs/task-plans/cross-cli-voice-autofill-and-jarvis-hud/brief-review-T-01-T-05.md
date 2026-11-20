# Brief — Review T-01 + T-05 — worker `rev-voicehud-t01-t05`

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `01-understanding.md`, `03-implementation-plan.md` §3–§4 (T-01, T-02, T-05), `amendment-T-01.md`, handoffs `handoff-dev-voicehud-t01.md` and `handoff-dev-voicehud-t05.md`. Code is in the worktree `/home/adroitminds/agent-workspace-kit-voice` (all untracked: `git status --short`).
2. **Task:** run `code-review-and-quality` + `code-simplification` on:
   - [ ] T-01: `core/voice/vocabulary.json`, `core/voice/RULES.md`. Look for entries that would corrupt correct text when applied whole-word and case-insensitively across *any* repo, RULES.md clarity/length (≤ 40 lines, loaded every turn), and whether the destructive-action guard is unambiguous.
   - [ ] T-05: `core/voice/hud.py`, `scripts/test_hud.py`, `scripts/fixtures/hud/*.json`. Look at correctness against the captured fixtures, the always-exit-0 guarantee, the 2-line guarantee, performance (runs on every render), sanitization of fixtures (no emails, tokens, session IDs), and dead lookups.
   - [ ] Rerun: `python3 -m unittest scripts/test_hud.py`, `python3 scripts/test_bootstrap.py`, `python3 scripts/test_map_workspace.py` in the worktree.
3. **Inputs:** the two handoffs + `amendment-T-01.md`.
4. **Code pointers:** as above. Known accepted limit: Claude `rate_limits` keys are unverified until T-06 (documented in the T-05 handoff); don't flag that as a defect.
5. **Output:** `review-T-01.md` and `review-T-05.md` in the plan folder. Each has a verdict `APPROVE` | `CHANGES REQUESTED`, findings ranked by severity with file:line, and the check outputs.
6. **Done when:** both review files are written with verdicts and the check results are pasted.
7. **Scope:** read-only on code. Write only the two review files. Do not fix anything yourself, and do not commit.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "rev-voicehud-t01-t05: <verdicts>"`.
