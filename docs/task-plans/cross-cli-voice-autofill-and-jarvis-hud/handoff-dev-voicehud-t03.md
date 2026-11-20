# Handoff — dev-voicehud-t03 (T-03)

**Status:** done, uncommitted. New files in worktree `/home/adroitminds/agent-workspace-kit-voice`: `core/voice/SKILL.md`, `core/voice/install.py`, `scripts/test_install.py`.
**Backup of this install:** `~/.ai-voice/backups/20261120-220205/` (only `.codex/AGENTS.md`). T-04 backups untouched.

## Verified
- `python3 -m unittest scripts/test_install.py` → OK (temp HOME with sentinel GEMINI.md: lines preserved byte-for-byte, abs path in GEMINI block, RULES text inlined in Codex block, 2nd run all `unchanged`, no new backup dir, no `settings.json`).
- `python3 scripts/test_bootstrap.py` → `bootstrap self-check: OK`; `python3 scripts/test_map_workspace.py` → `codebase-map self-check: OK`.
- `diff <(head -n 54 ~/.gemini/config/GEMINI.md) ~/.ai-voice/backups/20261120-214913/.gemini/config/GEMINI.md` → empty.

### Real install, run 1
```
unchanged ~/.ai-voice/RULES.md
unchanged ~/.ai-voice/vocabulary.json
created   ~/.ai-voice/autofill.py
created   ~/.ai-voice/hud.py
created   ~/.claude/skills/v/SKILL.md
created   ~/.gemini/config/skills/v/SKILL.md
created   ~/.codex/skills/v/SKILL.md
unchanged ~/.claude/CLAUDE.md
unchanged ~/.gemini/config/GEMINI.md
updated   ~/.codex/AGENTS.md      (pointer -> full RULES.md inlined)
```
### Run 2
All 10 lines `unchanged`; no new backup dir.

### `/v uh what does the boot strap test check` per engine (cwd = worktree, bare binaries in `cap-voicehud-<engine>`, killed + removed after)
| Engine | Syntax | Evidence |
|---|---|---|
| Claude Code 2.1.328 | `/v <text>` | Ran autofill; reply: "Autofill cleaned the request to 'What does the bootstrap test check' and resolved it to scripts/test_bootstrap.py with a score of 1.00" |
| agy 1.5.13 | `/v <text>` | "Ran 2 commands (python3 ~/.ai-voice/autofill.py "uh what does the boot strap test check" ×2)", then answered about test_bootstrap.py |
| Codex 0.171.0 | `$v <text>` (skill mention) | "Ran python3 ~/.ai-voice/autofill.py ..." → `[Resolved Context] scripts/test_bootstrap.py (1.00 · "bootstrap test")`, then answered |

**Gotcha:** `hc send` wraps text as `<hc from=…>/v …</hc>`, so `/v` is no longer at line start and Claude/agy treat it as plain text (they answered without running autofill — first attempt, not valid evidence). Slash invocation only works when typed raw: `hc keys <t> / v space …` then `enter`. Codex triggered fine through the envelope because `$v` is a mention.

## Inferred / not run
- Did not list skills via a `/skills` menu in each engine; evidence is that the skill ran.
- Did not test Codex with `/v`. Claude/agy/Codex runs used the real home config, not a clean profile.
- No commits. T-06 (status-line wiring) untouched: no `settings.json` / `config.toml` edits.

## Restore
`cp -a ~/.ai-voice/backups/20261120-220205/. ~/` (Codex AGENTS.md pointer), plus the plan §3 rollback.

## Amendment (dev-voicehud-t03b, 2026-11-20)
Changed only `core/voice/install.py`, `core/voice/SKILL.md`, `scripts/test_install.py` (worktree, uncommitted).
- **F1** `put()` skips the backup copy if the backup path already exists (oldest state kept). Test `test_backup_never_overwritten`.
- **F2** SKILL.md passes text via quoted heredoc `<<'VOICE_EOF'` + "If autofill fails, fall back to the raw text and tell the user."
- **F3** `re.subn`; markers present and count != 1 → `error <path>: malformed ai-voice block`, file untouched, exit 1 at end. Test `test_malformed_block_errors_and_leaves_file` (reversed, duplicate, stray-begin).
- **F4** engine skipped with `skipped <engine> (not installed)` if its root dir is missing; install loop is now a table of 3 engines. Test `test_skips_missing_engines` (HOME with only `~/.claude`).
- **F5** tests: replace path (pre-existing block + user text kept, RULES change → single block), `hud.py` executable. The existing test now pre-creates the 3 engine roots.

### Checks
`python3 -m unittest scripts/test_install.py` → `Ran 5 tests ... OK`; `python3 scripts/test_bootstrap.py` → `bootstrap self-check: OK`; `python3 scripts/test_map_workspace.py` → `codebase-map self-check: OK`.

### Real install run 1 (rc=0)
```
unchanged ~/.ai-voice/RULES.md
unchanged ~/.ai-voice/vocabulary.json
unchanged ~/.ai-voice/autofill.py
unchanged ~/.ai-voice/hud.py
updated   ~/.claude/skills/v/SKILL.md
unchanged ~/.claude/CLAUDE.md
updated   ~/.gemini/config/skills/v/SKILL.md
unchanged ~/.gemini/config/GEMINI.md
updated   ~/.codex/skills/v/SKILL.md
unchanged ~/.codex/AGENTS.md
```
### Run 2 (rc=0): all 10 lines `unchanged`.

### Injection probe (Claude Code 2.1.328, `cap-voicehud-claude` via `sh -c claude`, killed + removed)
`hc keys` cannot type `$` or `(` (only named keys; `shift+4` gives `4`). So I typed `/ v space` with `hc keys`, then `hc send` for the text. The line stayed at the start so the slash command ran:
`/v <hc from="t137 dev-voicehud-t03b">uh what is $(echo INJECTED) and `echo TICK` in this text</hc>`
Claude ran 1 shell command (the heredoc autofill). Autofill returned `what is $(echo INJECTED) and `echo TICK` in this text` (only "uh" dropped). Claude said the literals came back unexpanded, and neither `INJECTED` nor `TICK` appeared as output, so nothing was executed.
**Not run / limits:** I did not inspect the raw shell tool call beyond Claude's own description. agy and Codex were not re-probed (the brief asked for Claude only). The `<hc>` envelope was part of the text, which is why the literal is wrapped in the tag.

## Amendment 2 (dev-voicehud-t03b, R1)
`scripts/test_install.py` only: `test_backup_never_overwritten` now asserts just the oldest backup (`sorted(glob(...))[0]`) equals `original\n`, so a second-boundary straddle (2nd backup dir) no longer fails it. No sleeps, no code change.
**Verified:** `for i in $(seq 40); do python3 -m unittest scripts/test_install.py -q || echo FAIL; done` → 0 FAIL. Final `unittest` → `Ran 5 tests ... OK`; `test_bootstrap.py` → `bootstrap self-check: OK`; `test_map_workspace.py` → `codebase-map self-check: OK`.
