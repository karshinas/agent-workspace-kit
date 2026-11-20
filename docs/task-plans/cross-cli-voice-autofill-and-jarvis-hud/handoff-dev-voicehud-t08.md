# Handoff — dev-voicehud-t08 (T-08 cheat sheet)

## Changed
- Created `core/voice/CHEATSHEET.md` (68 lines, uncommitted). No other file edited; restore/rm commands NOT run.

## Verified
- `wc -l core/voice/CHEATSHEET.md` → 68 (≤ 80).
- Before/after example is real output of `python3 core/voice/autofill.py "uh basically what does the boot strap test check"`.
- Backup table taken from `find ~/.ai-voice/backups -type f` (5 dirs).
- Install run 1 (rc=0): only `created /home/adroitminds/.ai-voice/CHEATSHEET.md`; the other 10 lines `unchanged`.
- Install run 2 (rc=0): all 11 lines `unchanged`.
- Checks: `test_bootstrap.py` → "bootstrap self-check: OK"; `test_map_workspace.py` → "codebase-map self-check: OK".

## Inferred / not run
- `$v` / Codex and `/v` syntax copied from the T-03 handoff, not re-run here.
- The `cp -a` restore and `rm` commands are user-facing and untested by design.
- HUD colour thresholds and `monthly N% left` come from the brief, not re-checked against hud.py.
- The "paths/URLs/flags/backticks unchanged" claim is from the brief and the autofill code guard, not re-tested.
- Cheatsheet lists the 5 backup dirs existing now; later installs add more.

## Fix (restore order, requested by t128)
- `core/voice/CHEATSHEET.md` restore now "newest first, oldest last" with the loop `for d in $(ls -1r ~/.ai-voice/backups); do cp -a ~/.ai-voice/backups/$d/. ~/; done` (user-run command, not executed). Still 68 lines.
- Install re-run 1: only `updated /home/adroitminds/.ai-voice/CHEATSHEET.md`, other 10 `unchanged`. Re-run 2: no line other than `unchanged`.
- Worktree checks not re-run after this doc-only edit.
