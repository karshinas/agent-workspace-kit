# Brief — T-04 · Always-on rules wiring ×3 — worker `dev-voicehud-t04`

User approved (Q3 always-on, Q5 home writes with backups).

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `00-snapshot.md`, `02-existing-flow.md` §2, `03-implementation-plan.md` §3 (backup convention) + §4 T-04, and the PROGRESS.md run log (GEMINI.md drift note). Source files: worktree `/home/adroitminds/agent-workspace-kit-voice`, commit `744734d` (`core/voice/RULES.md`, `core/voice/vocabulary.json`).
2. **Task:**
   - [ ] Backup: `TS=$(date +%Y%m%d-%H%M%S)`, then copy each target that exists into `~/.ai-voice/backups/$TS/<path relative to ~>` with `cp -a`: `~/.gemini/config/GEMINI.md`, `~/.codex/AGENTS.md`. `~/.claude/CLAUDE.md` doesn't exist, so record "absent" in the handoff.
   - [ ] Install the rules source: `mkdir -p ~/.ai-voice && cp core/voice/RULES.md core/voice/vocabulary.json ~/.ai-voice/` (T-03 later copies the full set; identical files).
   - [ ] `~/.claude/CLAUDE.md` (new file): a marked block `<!-- ai-voice:begin -->` / `@~/.ai-voice/RULES.md` / `<!-- ai-voice:end -->`.
   - [ ] agy: first **verify whether agy expands `@~/path` imports in `~/.gemini/config/GEMINI.md`**. Test it non-destructively with a throwaway marker file and a session-only setting if possible, or with a temp `GEMINI.md` in a temp workspace: `agy -p "Repeat the secret word from your rules"` with the word only in the imported file. Then **append** to `~/.gemini/config/GEMINI.md` a marked block containing either `@~/.ai-voice/RULES.md` (if import works) or a one-line pointer: "Voice input rules: read and follow `~/.ai-voice/RULES.md` when input looks dictated." Never modify existing lines.
   - [ ] Codex: verify the same for `~/.codex/AGENTS.md` (Codex does not document `@` imports, so expect a pointer). Write the marked block to the (currently empty) file.
   - [ ] Idempotency: the edit procedure checks for `ai-voice:begin` and replaces the block instead of appending a second one. Run it twice and show that the file is unchanged on the second run.
3. **Inputs:** `handoff-gitsync-voicehud-t00.md`, `review-T-01.md` (final RULES.md content approved).
4. **Code pointers:** `~/.gemini/config/GEMINI.md` (Herdr rules, now 54 lines); `~/.codex/AGENTS.md` (0 bytes).
5. **Output:** `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/handoff-dev-voicehud-t04.md` (herdr-protocol §3) with backup path, `@import` verification evidence per engine, the diffs, and the idempotency proof.
6. **Done when:** `diff <(head -n $(wc -l < BACKUP_GEMINI) ~/.gemini/config/GEMINI.md) BACKUP_GEMINI` is empty (original lines byte-identical); the second run changes nothing (`sha256sum` before/after); a fresh non-interactive session in each engine (`claude -p`, `agy -p`, `codex exec`) answers "what must you do before a destructive action from dictated input?" consistently with RULES.md (paste the answers; keep the prompts harmless).
7. **Scope:** may write `~/.ai-voice/{RULES.md,vocabulary.json,backups/}`, `~/.claude/CLAUDE.md`, `~/.gemini/config/GEMINI.md` (append block only), `~/.codex/AGENTS.md`, and temp files under `/tmp/voicehud-*`. Must NOT touch any settings.json/config.toml, skills dirs (T-03), repo files, or `core/voice/autofill.py` (T-02 is working in the worktree right now). No commits.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "dev-voicehud-t04: <status>"`.
