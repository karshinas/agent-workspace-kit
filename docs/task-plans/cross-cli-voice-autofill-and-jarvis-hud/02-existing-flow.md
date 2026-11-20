# 02 · Existing Flow & Reuse

All facts from the 2026-11-20 snapshot (`00-snapshot.md`). Each row says how it was verified.

## 1. Voice code already in this repo (reuse, don't duplicate)
| File | What it does | Evidence |
|---|---|---|
| `scripts/voice_prompt.py` (318 lines) | Record → STT → **LLM** "elevation" (Gemini API or `agy --print`) → coaching diff → prefill. Its phonetic fixes are hard-coded inside `SYSTEM_PROMPT` (`scripts/voice_prompt.py:47`). `get_git_context()` at `:62`. | read |
| `scripts/voice_wrap.py` (473 lines) | PTY wrapper for `agy`/`claude`/`codex` with Ctrl+Space push-to-talk, Herdr labels, bracketed-paste injection. | read |
| `scripts/test_voice_prompt.py` | unittest suite for the two above. | read |
| `scripts/bootstrap.py:781` | `agentkit voice` → `voice_prompt.py`. | grep |
| `docs/task-plans/herdr-voice-coach-refinements/` | Prior task, COMPLETE (T-01..T-08). | PROGRESS.md |

**Relationship:** the existing tools are LLM-based and wrap the CLI from outside. The new layer is deterministic and runs inside each CLI via `/v`. They complement each other. Reuse point: `vocabulary.json` becomes the single list of phonetic fixes. Making `voice_prompt.py` read it is **out of scope** (optional follow-up).

## 2. Per-engine integration points
| Engine | Rules file | `/v` entry | Status line | Evidence |
|---|---|---|---|---|
| Claude Code | `~/.claude/CLAUDE.md` (absent; supports `@~/path` imports) | `~/.claude/skills/v/SKILL.md`, which shows as `/v` | `settings.json` → `statusLine {type: command, command}`. Stdin JSON: `model`, `workspace`, `context_window`, `rate_limits` (per Claude Code docs; **T-05 captures a real payload before coding against it**). Current value is broken. | `ls`, settings.json parse |
| agy 1.5.13 | `~/.gemini/config/GEMINI.md` (keep). `@import` support **unverified**. | `~/.gemini/config/skills/v/SKILL.md`. Skills appear in the `/` menu. | `settings.json` → `statusLine` with `command`, `padding`, `stack_with_default`. Payload has `model`, `context_window`, `quota` (buckets), `cost`, `conversation_title`, `subagents`. **No `vcs`/git field found**, so the HUD reads git itself. | `agy changelog`, binary JSON tags |
| Codex 0.171.0 | `~/.codex/AGENTS.md` (exists, empty) | `~/.codex/skills/v/SKILL.md`. `~/.codex/prompts/` **no evidence it is still read**, so it is dropped. Invocation syntax (`/v` vs `$v`) **to verify in T-03**. | `config.toml` `[tui] status_line = [...]`. Items `model-with-reasoning`, `git-branch`, `context-used`, `five-hour-limit`, `weekly-limit` all exist in the binary. `[tui]` table already exists, so **append to it, don't add a second `[tui]` header** (invalid TOML). | `strings` on codex binary |

## 3. Corrections to the earlier draft
- The earlier draft said "`~/.claude/` not yet present": wrong. It's present, with a broken status line.
- The earlier draft said "`~/.codex/` not yet present": wrong. It's present; `AGENTS.md` is empty and `config.toml` already has `[tui]`.
- `~/.gemini/commands/v.toml` and `commands/v.md` (a Gemini CLI convention) were dropped. agy's changelog says `commands/` folders are not loaded by plugins, and nothing shows a global commands dir. A skill is the supported path.
- The planned "two separate `statusline.sh`" was replaced by one renderer with two small payload adapters. The 10-block bar logic would otherwise be duplicated.
- A single `SKILL.md` serves all three engines (same frontmatter format).

## 4. Impact areas / blast radius
- Home configs: `~/.claude/settings.json`, `~/.gemini/antigravity-cli/settings.json`, `~/.codex/config.toml`, `~/.codex/AGENTS.md`, `~/.gemini/config/GEMINI.md`. A malformed edit can break CLI startup, so every edit is backed up first and validated afterwards (`json.load` / `tomllib.load`).
- Status line runs on every render. A slow or crashing script degrades the TUI, so: stdlib only, no network, a `git` call with a timeout, and exit 0 on any error.
- Repo: only new files (if Q1 = repo-versioned). No existing scripts are modified.
