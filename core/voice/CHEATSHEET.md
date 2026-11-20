# Voice cheat sheet

## `/v` per engine
| Engine | Syntax |
|---|---|
| Claude Code | `/v <text>` (type it raw; must start the line) |
| agy | `/v <text>` |
| Codex | `$v <text>` |

Before: `uh basically what does the boot strap test check`
After (`python3 ~/.ai-voice/autofill.py "<text>"`):
```
what does the bootstrap test check

[Resolved Context]
- scripts/bootstrap.py (1.00 · "bootstrap")
- scripts/test_bootstrap.py (1.00 · "bootstrap test")
```

## What gets fixed
| Heard | Becomes | | Heard | Becomes |
|---|---|---|---|---|
| fast if i | Fastify | | vie test | Vitest |
| pie test | pytest | | herder | Herdr |
| a g y | agy | | code ex | Codex |
| type script | TypeScript | | git hub | GitHub |
| post gress | Postgres | | play right | Playwright |
| api / json / cli / pr | API / JSON / CLI / PR | | claude code | Claude Code |

Whole-utterance shorthands: `run the checks` → project check commands, `check the diff` → `git diff`, `show status` → `git status`.
Fillers (uh, um, basically, so yeah...) are dropped. Paths, URLs, flags and backticks are never changed.
Add your own: edit `core/voice/vocabulary.json`, then re-run the installer.

## Safety
Destructive actions from `/v` or dictated input (rm -rf, reset --hard, force-push, drop, deploy...) are restated and need an explicit "yes".

## HUD legend
- Line 1: `model · repo · branch`
- Line 2: `CTX` / `5H` / `WK` bars: green < 60, amber < 85, red >= 85, `--` = not reported.
- Codex uses its native status line (`~/.codex/config.toml` `[tui] status_line`); on this account it shows `monthly N% left`.
- `[PONYTAIL]` badge is Claude only.
- Wiring: `statusLine` in `~/.claude/settings.json` and `~/.gemini/antigravity-cli/settings.json`.

## Install / update
`python3 core/voice/install.py` from the kit. Idempotent; backs up any file it changes first.

## Restore / uninstall (commands for YOU to run; the agent never runs them)
Backups in `~/.ai-voice/backups/<ts>/`:
| Dir | Holds |
|---|---|
| 20261120-213935 | `.codex/config.toml` |
| 20261120-214913 | `.codex/AGENTS.md`, `.gemini/config/GEMINI.md` |
| 20261120-220205 | `.codex/AGENTS.md` |
| 20261120-220910 | `v/SKILL.md` for `.claude/skills`, `.codex/skills`, `.gemini/config/skills` |
| 20261120-221411 | `.claude/settings.json`, `.gemini/antigravity-cli/settings.json` |

Restore newest first, oldest last (so each file ends at its oldest = pre-install backup):
```
for d in $(ls -1r ~/.ai-voice/backups); do cp -a ~/.ai-voice/backups/$d/. ~/; done
```
Then remove what did not exist before:
```
rm ~/.claude/CLAUDE.md
rm -r ~/.claude/skills/v ~/.codex/skills/v ~/.gemini/config/skills/v
```

## Privacy
`~/.ai-voice/cache/last-*.json` exist only if `AI_VOICE_HUD_CAPTURE=1` was set. They hold raw payloads (session IDs, email), are local, and are safe to delete.
