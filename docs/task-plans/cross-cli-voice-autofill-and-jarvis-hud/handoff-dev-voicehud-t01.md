# Handoff — dev-voicehud-t01 (T-01 Vocabulary + RULES.md)

Status: DONE (uncommitted, per brief; Tech Lead commits after review)
Worktree: /home/adroitminds/agent-workspace-kit-voice (branch feature/cross-cli-voice-autofill-and-jarvis-hud)

## Files created (only these)
- core/voice/vocabulary.json — 79 entries: phonetic_fixes 27, acronyms_and_names 32, prompt_shorthands 4, fillers 16. All keys lowercase. Seeded with both pairs from scripts/voice_prompt.py:47 ("fast if i", "vie test") plus every brief example.
- core/voice/RULES.md — 24 lines.

## Verification (actually run)
- json.load with duplicate-key-raising object_pairs_hook + lowercase-key assert: passed (counts above).
- `wc -l core/voice/RULES.md`: 24 (≤ 40) — passed.
- `python3 scripts/test_bootstrap.py`: "bootstrap self-check: OK" — passed.
- `python3 scripts/test_map_workspace.py`: "codebase-map self-check: OK" — passed.
- `git status --short`: only `?? core/voice/`.

## Notes for reviewer / T-02
- `prompt_shorthands["run the checks"/"run the tests"]` expand to the AGENTS.md §1 check command.
- Fillers include ambiguous words ("like", "right", "actually"); T-02 should strip them only as standalone words, and be careful with "right" (e.g. "right click", "turn right").
- Acronym map has `"agy": "agy"` and `"pr": "PR"`; T-02 must skip backticked spans and match whole words only.
- Nothing in ~ or main checkout touched; no commits.

## Amendment (per amendment-T-01.md) — vocabulary.json only
- fillers: removed `like, right, actually, kind of, sort of, i mean`; now `uh, um, umm, uhh, er, ah, you know, so yeah, yeah so, basically` (10).
- acronyms_and_names: removed `cd` (as instructed), plus `ssh` (a shell command by itself) and the no-op identity entries `pytest`, `agy`. Kept `ci`, `pr`, `claude`, `codex`, `github`, etc. per the amendment (T-02 enforces path/URL/filename exclusion). Note: `claude`, `gemini`, `codex`, `herdr`, `playwright` are also CLI command names; recasing them in a bare command position is a T-02 risk.
- prompt_shorthands: `run the checks`/`run the tests` → "run the project's check commands (AGENTS.md → Project facts)"; `check the diff`/`show status` unchanged.
- Rerun: JSON loads, dupe-hook passes, keys lowercase, counts: phonetic_fixes 27, acronyms 28, shorthands 4, fillers 10 (69 total). test_bootstrap and test_map_workspace pass. RULES.md untouched.

## Amendment 2 (per amendment-T-01b.md) — vocabulary.json + RULES.md
vocabulary.json:
- F1: fillers: removed `you know` → `uh, um, umm, uhh, er, ah, so yeah, yeah so, basically` (9).
- F2: prompt_shorthands: removed `run the tests`; kept `run the checks`, `check the diff`, `show status` (3). (Whole-utterance matching is T-02's job.)
- F3: phonetic_fixes: removed `jason`, `codecs` (25 left); `herder`, `play right` kept.
- F4: acronyms_and_names: removed `claude`, `codex`, `gemini`, `herdr`, `vitest`, `playwright` (22 left); `claude code` kept.
RULES.md (now 25 lines):
- F5: vocabulary line limited to dictated prose, never code/backticks/paths/filenames/URLs/commands; don't open the vocab file unless input looks dictated.
- F6 (modified): guard trigger = input via `/v`, or has `[Resolved Context]`, or judged dictated (NOT widened to all typed input). Example list extended with `git branch -D`, `git checkout -- .`/`git restore .`, `git stash drop/clear`, `git rebase` of pushed history, `>` overwrite, `docker system prune`, deploy/publish; marked "For example".
- F7: filler line now says "when used as filler" with a "look like the header" example.
Output:
- JSON load + dupe hook + lowercase keys: passed; counts {'phonetic_fixes': 25, 'acronyms_and_names': 22, 'prompt_shorthands': 3, 'fillers': 9} = 59
- `wc -l core/voice/RULES.md`: 25
- `python3 scripts/test_bootstrap.py`: bootstrap self-check: OK
- `python3 scripts/test_map_workspace.py`: codebase-map self-check: OK
- git status shows `core/voice/` plus T-05's `scripts/fixtures/` and `scripts/test_hud.py` (not mine, untouched).
