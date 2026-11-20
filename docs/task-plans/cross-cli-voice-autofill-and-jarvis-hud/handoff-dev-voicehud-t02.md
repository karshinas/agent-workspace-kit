# Handoff — dev-voicehud-t02 (T-02 autofill.py + tests)

**Status:** done, uncommitted, in worktree `/home/adroitminds/agent-workspace-kit-voice`.

## Changed
- `core/voice/autofill.py` (new, chmod +x, stdlib only)
- `scripts/test_autofill.py` (new, 13 unittest cases)
- `core/voice/vocabulary.json`: **not edited** (AC1 needed no new entries).

## Verified
- `python3 -m unittest scripts/test_autofill.py` → `Ran 13 tests ... OK`.
- Repo checks: `python3 scripts/test_bootstrap.py` → `bootstrap self-check: OK`; `python3 scripts/test_map_workspace.py` → `codebase-map self-check: OK`.
- AC1 (`python3 core/voice/autofill.py "uh run the boot strap test with pie test"`, in worktree):
  ```
  run the bootstrap test with pytest

  [Resolved Context]
  - scripts/bootstrap.py (1.00)
  - scripts/test_bootstrap.py (1.00)
  ```
- Timing, 10 runs of AC1, ms sorted: 168 169 176 183 196 206 207 240 283 328 → median (5th/6th) = **201 ms** (< 300).
- Covered by tests: each replacement type, longest-phrase-first, fillers + space collapse, backticks, path guard (`settings.json`, `~/.codex/config.toml`, `github.com`), shorthand whole-utterance vs mid-sentence, missing/invalid vocab (exit 0, passthrough, stderr warning), stdin input, non-repo temp dir (skips `node_modules`), no-match → no block, AC1.

## Design notes
- Path/URL guard: match is skipped if glued to `. / ~ : @ \` before, or after when followed by a non-space (so a sentence-final `.` still allows a rewrite).
- Token-sorted comparison form added in resolve, so "bootstrap test" matches `test_bootstrap` (plain join scores ~0.64 and would miss it).
- Stems are deduplicated and `quick_ratio` prefilters keep it fast.
- On missing/invalid vocab, the resolve step is also skipped (strict passthrough).

## Inferred / not run
- Not benchmarked with a 5000-file repo; only this repo (small) and temp dirs.
- Non-git `os.walk` depth ≤ 4 and the 5000 cap are implemented but the cap isn't tested.
- Single/short grams must total ≥ 3 chars to be compared (my addition to cut noise; not in brief).
- Not committed, per brief.

## Amendment (review-T-02 / amendment-T-02) — all 8 items applied
Files: `core/voice/autofill.py`, `scripts/test_autofill.py` only (vocabulary.json/RULES.md untouched).
- F1: resolve drops words containing `. / ~ : @ \` (trailing punctuation stripped first); skipped when a shorthand fired (`clean` now returns `(text, fired)`).
- F2: `-` added to both guard classes.
- F3: resolved lines are now `- <path> (<score:.2f> · "<matched words>")` (§3 contract text updated accordingly).
- F4: phonetic_fixes → fillers → acronyms.
- F5: `main` wraps clean/resolve in `try/except Exception` → stderr warning, raw text, exit 0.
- F6: orphan commas collapsed. F7: `load_vocab` returns `None` on error, so `{}` still resolves.
- F8: 7 new tests (20 total); temp dirs cleaned (module-level `TemporaryDirectory`, `with` blocks).

Evidence (worktree):
- `python3 -m unittest scripts/test_autofill.py` → `Ran 20 tests ... OK`; both check commands → `bootstrap self-check: OK`, `codebase-map self-check: OK`.
- AC1 → `run the bootstrap test with pytest` + `scripts/bootstrap.py (1.00 · "bootstrap")`, `scripts/test_bootstrap.py (1.00 · "bootstrap test")`.
- Timing 10 runs (ms): 54 55 55 58 58 58 59 59 60 102 → median 58 ms.
- Probes: `open ~/.codex/config.toml` → unchanged, no block; `run the checks` → expansion, no block; `--json` and `api-gateway.ts` unchanged; `dock er` → `Docker`; `so, uh, run it` → `so, run it`; `fix the main bug in the readme` → `README.md (1.00 · "readme")`; `what is the voice prompt doing` → `voice_prompt.py (1.00 · "voice prompt")`, `test_voice_prompt.py (0.91 · "the voice prompt")`; bad schema → stderr warning, raw text, exit 0.
- Not run: 5000-file cap benchmark/test.

## Amendment 2 (re-review R1)
- Moved the space-collapse and orphan-comma `re.sub`s into `run(seg)` in `core/voice/autofill.py`, so backticked spans stay byte-identical; the final `.strip()` stays on the whole text.
- New test `test_backtick_whitespace_and_commas_untouched`: ``run `a  b` and `f(x,,y)` now`` is unchanged.
- Evidence: `python3 -m unittest scripts/test_autofill.py` → `Ran 21 tests ... OK`; AC1 output unchanged (`run the bootstrap test with pytest` + both bootstrap files); `bootstrap self-check: OK`, `codebase-map self-check: OK`.
- Not run: timing rerun (change is two regexes per segment, not on the hot path).
