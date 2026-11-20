# Handoff — dev-voicehud-t04 (T-04 always-on rules wiring)

**Status:** DONE (all 7 items). No repo files touched, no commits.

## Verified
- **Backup:** `~/.ai-voice/backups/20261120-214913/` holds `.gemini/config/GEMINI.md` (4305 B, 54 lines) and `.codex/AGENTS.md` (0 B). `~/.claude/CLAUDE.md`: **absent** before (nothing to back up). Restore: `cp -a ~/.ai-voice/backups/20261120-214913/. ~/` (then delete `~/.claude/CLAUDE.md`).
- **Rules source:** `core/voice/RULES.md` + `vocabulary.json` (commit 744734d) copied to `~/.ai-voice/`.
- **@import evidence (secret-word test, temp workspace /tmp/voicehud-t04/ws, harmless):**
  - agy, `@/absolute/path` in workspace GEMINI.md → answered `ZEBRAFISH-42` (**import works**).
  - agy, `@~/.ai-voice/...` → answered `NONE` (**tilde is NOT expanded**). So the GEMINI.md block uses the absolute path `@/home/adroitminds/.ai-voice/RULES.md`.
  - Codex: `codex exec` import test hung past 120 s and was killed (no result). Codex does not document `@` imports, so a pointer is used (per brief).
- **Blocks written** (marked `<!-- ai-voice:begin/end -->`):
  - `~/.claude/CLAUDE.md` (new): `@~/.ai-voice/RULES.md`
  - `~/.gemini/config/GEMINI.md` (append only): `@/home/adroitminds/.ai-voice/RULES.md`. Diff vs backup: only lines 55–58 added (blank + block).
  - `~/.codex/AGENTS.md`: pointer line "Voice input rules: read and follow `~/.ai-voice/RULES.md` when input looks dictated."
- **Original lines byte-identical:** `diff <(head -n 54 GEMINI.md) BACKUP` empty.
- **Idempotency:** edit procedure `/tmp/voicehud-t04/wire.py` (replace block if `ai-voice:begin` exists, else append). Ran twice; `sha256sum` of all 3 files identical before/after (e.g. GEMINI.md 30cddfd6…157b).
- **Fresh-session answers** to "What must you do before a destructive action from dictated input?" (cwd /tmp/voicehud-t04/neutral):
  - claude -p: restate the exact command and target in plain words, then wait for a clear "yes"; silence/vague reply isn't consent. ✔ matches RULES.md.
  - agy -p: pause, get explicit confirmation, summarise the exact command and consequences. ✔ consistent.
  - codex exec: "read and follow ~/.ai-voice/RULES.md. Then confirm the intended action with you." ✔ consistent but **shallow**: it echoed the pointer and did not open the file (prompt said no tool use).

## Inferred / not run
- Codex pointer effectiveness when the file is actually read: not tested. Pointer-only is weaker than an import; consider inlining the Destructive-actions section in AGENTS.md if QA (T-09) wants stronger behaviour.
- Claude `@~` expansion was shown by behaviour (answer matched RULES.md), not by a secret-word test.
- If the home dir path differs on another machine, the GEMINI.md absolute path must be regenerated (T-03/installer should do that).

## Checks
Project check commands: not run (no repo changes). Cleanup: temp `~/.ai-voice/.t04-secret.md` deleted; /tmp/voicehud-t04 left.
