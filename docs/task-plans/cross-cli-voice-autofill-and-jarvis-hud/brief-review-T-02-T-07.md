# Brief — Review T-02 + T-07 — worker `rev-voicehud-t01-t05` (reused; the codex-first reviewer chain is broken)

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `brief-T-02.md`, `brief-T-07.md`, `handoff-dev-voicehud-t02.md`, `handoff-dev-voicehud-t07.md`, `01-understanding.md` (edge cases + AC1). Code: worktree `/home/adroitminds/agent-workspace-kit-voice` (T-02 files are untracked: `core/voice/autofill.py`, `scripts/test_autofill.py`).
2. **Task:**
   - [ ] T-02 (`code-review-and-quality` + `code-simplification`): correctness against brief-T-02 (whole-word, backtick, path/URL guard, whole-utterance shorthands, fallback on a missing vocabulary file, depth/cap, threshold), test quality, speed (the dev reports a median of 201 ms against a < 300 ms target). **Weigh these two observations from the Tech Lead:** (a) a word inside a path the user typed out still triggers resolution: `"~/.codex/config.toml"` → `core/templates/codex.md (1.00)`; (b) resolution runs on the *expanded* shorthand, so `"run the checks"` → `AGENTS.md`, `core/config/AGENTS.md.template`. Should resolution use only the spoken prose (excluding explicit paths/backticks and shorthand expansions)? Also: do scores of 1.00 for several files make the score useless as a confidence signal (RULES.md tells agents to confirm low scores)?
   - [ ] T-07: `diff ~/.ai-voice/backups/20261120-213935/.codex/config.toml ~/.codex/config.toml` (one added line, inside `[tui]`), and parse it with `python3 -c "import pip._vendor.tomli as t;print(t.loads(open('$HOME/.codex/config.toml').read())['tui'])"` (python 3.10 has no tomllib).
   - [ ] Run in the worktree: `python3 -m unittest scripts/test_autofill.py`, `python3 scripts/test_bootstrap.py`, `python3 scripts/test_map_workspace.py`.
3. **Inputs:** the two handoffs.
4. **Code pointers:** `core/voice/autofill.py` (124 lines), `core/voice/vocabulary.json` (approved in T-01), `core/voice/RULES.md`.
5. **Output:** `review-T-02.md` and `review-T-07.md` in the plan folder, each with an `APPROVE` | `CHANGES REQUESTED` verdict, ranked findings with file:line, and pasted check output.
6. **Done when:** both files are written with verdicts and the checks have actually run.
7. **Scope:** read-only on code and home files. Write only the two review files. No fixes, no commits.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "rev-voicehud-t01-t05: T-02 <verdict>, T-07 <verdict>"`.
