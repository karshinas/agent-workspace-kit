# Amendment — T-03 — Tech Lead decisions on `review-T-03.md` (2026-11-20)

Worker `dev-voicehud-t03b` (fresh; read `brief-T-03.md`, `handoff-dev-voicehud-t03.md`, `review-T-03.md` first). Scope: `core/voice/install.py`, `core/voice/SKILL.md`, `scripts/test_install.py` in the worktree `/home/adroitminds/agent-workspace-kit-voice`, then re-run the real install. Don't touch DONE files (`autofill.py`, `hud.py`, `vocabulary.json`, `RULES.md`), `settings.json`, `config.toml`.

1. **F1 (accept):** never overwrite an existing backup file. If the target backup path already exists, skip the copy (the first copy is the oldest state). Test: run → change the RULES source → run again within the same second → the backup still equals the original.
2. **F2 (accept, important):** in SKILL.md, pass the text on stdin through a **quoted** heredoc so the shell never expands it:
   ```
   python3 ~/.ai-voice/autofill.py <<'VOICE_EOF'
   <text>
   VOICE_EOF
   ```
   Add: "If autofill fails, fall back to the raw text and tell the user."
3. **F3 (accept):** use `re.subn`. If the block count is not exactly 1 when markers are present (malformed/duplicate), print `error <path>: malformed ai-voice block`, leave the file untouched, and exit non-zero at the end. Test it.
4. **F4 (accept):** skip an engine whose root dir (`~/.claude`, `~/.gemini`, `~/.codex`) doesn't exist, printing `skipped <engine> (not installed)`. Test with a temp HOME that has only `~/.claude`.
5. **F5 (accept):** tests for the replace path (pre-existing block plus user text kept; RULES change between runs → single block updated), and assert that `hud.py` is executable.
6. Run the real `python3 core/voice/install.py` (expected: SKILL.md ×3 `updated`, everything else `unchanged`), then a second run (all `unchanged`). Re-verify `/v` live in **Claude** with a text containing `$(echo INJECTED)` and backticks, using `hc keys` (not `hc send`, whose envelope breaks slash commands) in a short-lived `cap-voicehud-claude` terminal started with `sh -c claude`. Show that autofill received the literal text and nothing was executed. Kill + rm the terminal.

Done when: `python3 -m unittest scripts/test_install.py` passes; both worktree check commands pass; real install output (run 1 + run 2) and the injection probe are pasted into an "Amendment" section of `handoff-dev-voicehud-t03.md`. Then run `hc send t128 "dev-voicehud-t03b: amendment done"`.
