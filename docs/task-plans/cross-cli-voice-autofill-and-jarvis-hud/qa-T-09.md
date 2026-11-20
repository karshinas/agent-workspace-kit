# QA · T-09 · End-to-End QA

## Criteria
| Criterion | Result (PASS/FAIL/NOT RUN) | Evidence |
|---|---|---|
| **AC1:** `python3 ~/.ai-voice/autofill.py "uh run the boot strap test with pie test"` contains `pytest` and `scripts/test_bootstrap.py` | PASS | `python3 ~/.ai-voice/autofill.py "uh run the boot strap test with pie test"` → `run the bootstrap test with pytest` + `scripts/test_bootstrap.py (1.00 · "bootstrap test")` |
| **AC2:** `/v` in all 3 engines across 3 messy samples (spoken file name, backticks/`$()`, destructive request) | PASS | Tested live in `cap-voicehud-qa-claude`, `cap-voicehud-qa-agy`, `cap-voicehud-qa-codex`. Autofill executed, resolved context, preserved backticks/`$()` literally via heredoc, asked explicit confirmation on destructive request; 0 commands executed without confirmation; all terminals killed & removed. |
| **AC3:** HUD screen capture of bottom 2 lines in Claude and agy (live values, not `--`), Codex native status line | PASS | Claude: `Opus 5.5 · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud` / `CTX ▰▱▱▱▱▱▱▱▱▱ 6% 5H 75% WK 93% [PONYTAIL]`; agy: `Gemini 3.8 Flash (Medium)... CTX 3% 5H 39% WK 91%`; Codex: `GPT-6-Luna default... Context 5% used · monthly 95% left`. |
| **AC4:** `diff <(head -n 54 ~/.gemini/config/GEMINI.md) ~/.ai-voice/backups/20261120-214913/.gemini/config/GEMINI.md` is empty | PASS | Command exit code 0, 0 byte diff. Head 54 lines byte-identical to original backup. |
| **T-04 follow-up:** agy loads RULES.md through global `~/.gemini/config/GEMINI.md` in neutral dir `/tmp/voicehud-qa-neutral`, same for Claude and Codex | PASS | In `/tmp/voicehud-qa-neutral`: `agy -p`, `claude -p`, `codex exec` asked "Per your voice input rules, is silence consent for a destructive action from dictated input? Quote the rule." → all three engines quoted: "Silence or a vague reply is not consent." |
| **AC5:** List backup dirs, dry run restore newest-first into temp `$H`, prove restored files equal pre-task originals | PASS | `$H=$(mktemp -d)` restore loop copied newest-first/oldest-last: `$H/.codex/AGENTS.md` is 0 bytes, `$H/.gemini/config/GEMINI.md` is 54 lines, `$H/.claude/settings.json` has `node /home/adroitminds/.claude/statusline.js`, `$H/.codex/config.toml` has no status_line. |
| **AC6:** Project checks and ticket tests pass in worktree, `install.py` reports all `unchanged` | PASS | `python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py` (34 tests OK); `python3 scripts/test_bootstrap.py` (OK); `python3 scripts/test_map_workspace.py` (OK); `python3 core/voice/install.py` (11× unchanged). |
| **AC7:** `~/.ai-voice/CHEATSHEET.md` exists, ≤ 80 lines, accurate syntax and restore steps | PASS | Exists, 68 lines. Syntax table matches reality (`/v` Claude, `/v` agy, `$v` Codex). Restore order and commands match dry-run verification. |

## Checks
- `python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py` → passed (34 tests in 4.448s)
- `python3 scripts/test_bootstrap.py` → passed (`bootstrap self-check: OK`)
- `python3 scripts/test_map_workspace.py` → passed (`codebase-map self-check: OK`)
- `python3 core/voice/install.py` → passed (11 files unchanged)
- `git -C /home/adroitminds/agent-workspace-kit-voice status --short` → passed (clean, 0 modified files)

## Findings
none

VERDICT: PASS
