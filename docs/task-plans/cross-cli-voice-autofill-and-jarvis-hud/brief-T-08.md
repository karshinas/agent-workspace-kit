# Brief — T-08 · Cheat sheet — worker `dev-voicehud-t08`

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `01-understanding.md`, the PROGRESS.md run log (especially the T-03, T-04 follow-ups and T-06 entries), `handoff-dev-voicehud-t03.md` (per-engine `/v` syntax). Code: worktree `/home/adroitminds/agent-workspace-kit-voice`.
2. **Task:**
   - [ ] Write `core/voice/CHEATSHEET.md`, one page (≤ 80 lines), for the user:
     - **`/v` per engine:** Claude `/v <text>`, agy `/v <text>`, Codex `$v <text>`. Include one before/after example produced by actually running `autofill.py` (paste real output, including the `[Resolved Context]` line format `path (score · "words")`).
     - **What gets fixed:** a short table of the most useful `phonetic_fixes`/`acronyms_and_names`, plus the whole-utterance shorthands. Mention that paths, URLs, flags and backticks are never changed, and how to add your own entries (edit `core/voice/vocabulary.json`, then re-run the installer).
     - **Safety:** destructive actions from `/v`/dictated input are restated and confirmed.
     - **HUD legend:** line 1 `model · repo · branch`, line 2 `CTX/5H/WK` bars (green < 60, amber < 85, red ≥ 85, `--` = not reported). Codex uses its native status line; on this account it shows `monthly N% left`. `[PONYTAIL]` badge is Claude only.
     - **Install / update:** `python3 core/voice/install.py` from the kit (idempotent; backs up first). Status-line wiring lives in each `settings.json` (`statusLine`) / `~/.codex/config.toml` (`[tui] status_line`).
     - **Restore / uninstall:** list every backup dir under `~/.ai-voice/backups/` with what it holds. Restore = `cp -a ~/.ai-voice/backups/<ts>/. ~/`, oldest first. **Plus `rm ~/.claude/CLAUDE.md`** (it didn't exist before T-04), and remove `~/.{claude,codex}/skills/v`, `~/.gemini/config/skills/v`. Present the removal commands as commands for the user to run, not something the agent runs.
     - **Privacy note:** `~/.ai-voice/cache/last-*.json` only exist when `AI_VOICE_HUD_CAPTURE=1` was set; they hold raw payloads (session IDs, email), are safe to delete, and stay local.
   - [ ] Run `python3 core/voice/install.py` (expect `created ~/.ai-voice/CHEATSHEET.md`, everything else `unchanged`), then run it again (all `unchanged`).
3. **Inputs:** handoffs for T-03, T-04, T-06, T-07.
4. **Code pointers:** `core/voice/{vocabulary.json,RULES.md,install.py}`; `ls ~/.ai-voice/backups/*/` (read-only).
5. **Output:** `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/handoff-dev-voicehud-t08.md` with the install output.
6. **Done when:** CHEATSHEET.md ≤ 80 lines; every command in it was actually run or is a user-facing restore command marked as such; install runs 1 and 2 are pasted; both worktree check commands pass.
7. **Scope:** may create `core/voice/CHEATSHEET.md` and run the installer. Must NOT edit any other `core/voice/*` file, settings files, or the main checkout, and must not run the restore/rm commands. No commits.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "dev-voicehud-t08: <status>"`.
