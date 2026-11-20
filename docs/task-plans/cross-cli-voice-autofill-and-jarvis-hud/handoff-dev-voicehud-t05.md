# Handoff — dev-voicehud-t05 (T-05) — DONE (one caveat)

Files (worktree, uncommitted): `core/voice/hud.py`, `scripts/test_hud.py`, `scripts/fixtures/hud/{claude,agy}.json`.

## Captured top-level keys (live, interactive sessions)
- **claude** (v2.1.328): session_id, transcript_path, cwd, effort, model{id,display_name}, workspace{current_dir,project_dir,added_dirs,git_worktree}, version, output_style, cost, context_window{used_percentage,...}, exceeds_200k_tokens, fast_mode, thinking. Fixture sanitized (session_id, transcript_path; scratchpad_dir dropped).
- **agy** (v1.5.13): cwd, session_id, conversation_id, transcript_path, model{id,display_name,effort}, workspace, version, context_window, exceeds_200k_tokens, product, quota{3p-5h,3p-weekly,gemini-5h,gemini-weekly each {remaining_fraction,reset_time,reset_in_seconds}}, agent_state, vcs, cycle_mode, sandbox, plan_tier, email, terminal_width. Fixture sanitized (email, transcript_path).

## CAVEAT (needs a decision)
The Claude capture was taken at session start, before any API call: it has **no `rate_limits` key**, and `context_window.used_percentage` is null. `hud.py` reads `rate_limits.five_hour.used_percentage` / `rate_limits.seven_day.used_percentage` (Claude Code's documented names), which I did **not** verify from a live payload. Claude's 5H/WK therefore render `--` on the fixture. Fix: run with `AI_VOICE_HUD_CAPTURE=1` after T-06 wiring and check `~/.ai-voice/cache/last-claude.json` after one real turn.
Also: no branch key in either payload, so branch comes from `git rev-parse` (0.5 s timeout). agy 5H/WK use the `gemini-*` quota buckets (used = 100 − remaining_fraction·100); the `3p-*` buckets are ignored.

## Results
- `python3 -m unittest scripts/test_hud.py`: 5 tests OK.
- 20 runs, claude fixture: median 34.2 ms, max 70.1 ms (<50 ms median).
- Repo checks: test_bootstrap OK, test_map_workspace OK.
- Claude fixture output: `Opus 5.5 · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud` / `CTX ▱▱▱▱▱▱▱▱▱▱ --  5H ▱▱▱▱▱▱▱▱▱▱ --  WK ▱▱▱▱▱▱▱▱▱▱ -- [PONYTAIL]`
- Capture terminals `cap-voicehud-*` killed and removed. No home files edited, no commits.

## Amendment (tech-lead)
Ponytail badge now renders only for `--engine claude` (`render()` gives `''` for agy). `test_badge` asserts agy output has no `PONYTAIL` even when the flag exists. Re-run: test_hud 5/5 OK, test_bootstrap OK, test_map_workspace OK. Files touched: `core/voice/hud.py`, `scripts/test_hud.py`.

## Amendment 2 (tech-lead, per amendment-T-05.md)
- F1: line 1 gets ESC stripped and whitespace collapsed; test `display_name: "a\nb\x1b[31m"` → 2 lines.
- F2: removed guessed `worktree.branch`/`workspace.branch`; branch always from `git_branch(cwd)`.
- F3: `OverflowError` caught in `clamp`; test with `Infinity` keeps the 5H bar.
- F4: `__main__` catches `BaseException`; test `--engine bogus` → exit 0, 2 lines.
- F5: fixtures use `/home/user`, `plan_tier` dropped (fixture cwd no longer exists, so the branch renders `--` in fixture runs).
- Results: test_hud 8/8 OK; test_bootstrap OK; test_map_workspace OK.
- Timing caveat: host load average was ~13 (other workers running). Runs of 20: medians 73, 96, 86, 83 ms, then 37.4 ms (same run: bare `python3 -c pass` = 15.4 ms). The <50 ms target was only met in the last, quieter run; under load even bare Python startup inflates. Re-time on an idle host to confirm. Before the amendment (idle): 34 ms median.
