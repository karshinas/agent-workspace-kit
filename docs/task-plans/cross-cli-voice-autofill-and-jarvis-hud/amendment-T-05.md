# Amendment — T-05 — Tech Lead decisions on `review-T-05.md` (2026-11-20)

Verdict was APPROVE. These are cheap, so fix them now rather than in T-06. Scope: `core/voice/hud.py`, `scripts/test_hud.py`, `scripts/fixtures/hud/*.json`.

1. **F1:** collapse whitespace/newlines in line 1 (`" ".join(l1.split())`) and strip ESC (`\x1b`) from payload strings. Add a test with `"display_name": "a\nb"` asserting exactly 2 lines.
2. **F2:** delete the guessed `worktree.branch` / `workspace.branch` lookups and always use `git_branch(cwd)`. Re-add a branch key only if T-06's capture shows one.
3. **F3:** add `OverflowError` to `clamp`'s except tuple. Add a test: `Infinity` in `context_window.used_percentage` still renders the other fields.
4. **F4:** `__main__` guard catches `BaseException` (so a bad `--engine` still prints 2 lines, exit 0). Add a test.
5. **F5:** in the fixtures, replace `/home/adroitminds` with `/home/user` and drop `plan_tier`. Tests must still pass.
6. F6 (temp dir leak): skip.

Done when: `python3 -m unittest scripts/test_hud.py` passes, both worktree check commands pass, the 20-run median is still < 50 ms (paste it), and the handoff gets an "Amendment 2" section.
