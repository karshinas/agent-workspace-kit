# 03 · Implementation Plan — cross-cli-voice-autofill-and-jarvis-hud

## 1. Solution summary
A small deterministic voice layer plus one status-line renderer, shared by three CLIs.

```
dictation ──/v──▶ SKILL.md (same file in 3 engines) ──▶ autofill.py ──▶ vocabulary.json
                                                          └─ git ls-files (depth ≤ 4) ─▶ [Resolved Context]
always-on: RULES.md ◀── @import / marker block in CLAUDE.md · GEMINI.md · codex AGENTS.md

status JSON ──stdin──▶ hud.py --engine claude|agy ──▶ 2 ANSI lines        (Codex: native [tui] status_line)
```

| | Existing | New | Assumed / to verify |
|---|---|---|---|
| Voice | `voice_prompt.py`, `voice_wrap.py` (LLM-based, outside CLI) | `vocabulary.json`, `RULES.md`, `autofill.py`, `SKILL.md` | Codex skill invocation syntax (T-03); agy `@import` in GEMINI.md (T-04) |
| HUD | Claude statusLine (broken), ponytail badge script | `hud.py` (one renderer, two adapters), Codex `status_line` | Exact Claude/agy payload field names, captured in T-05 before coding |

Skipped on purpose: `~/.codex/prompts/v.md` (no evidence Codex 0.171 still reads it) · `~/.gemini/commands/v.toml` + `commands/v.md` (no evidence agy loads them; skills work) · making `voice_prompt.py` read `vocabulary.json` (follow-up) · narrow-terminal HUD layout.

## 2. Open questions — must be answered at the go gate
- **Q1 · Where the source lives.** (A) Write files straight into `~/.ai-voice/` as originally specified. That gives no version control, and the tests become a `--self-test` flag. **(B, recommended)** Source lives in the repo under `core/voice/` with tests in `scripts/`, then gets copied into `~/.ai-voice/` by T-03. That gives versioning, review diffs and a git rollback. The ticket list is the same for both; only the file paths change.
- **Q2 · Branch (only if B).** **Recommended:** `git worktree add ../agent-workspace-kit-voice -b feature/cross-cli-voice-autofill-and-jarvis-hud master`. It needs no stash and leaves the dirty `feat/skill-hardening` tree alone. Alternative: `sync-branch` with a stash.
- **Q3 · Always-on rules.** Load `RULES.md` in every session of all 3 CLIs (so the CLIs' own voice dictation gets cleaned up too, at the cost of context tokens every turn), or only when `/v` is used? Recommended: always-on, with RULES.md kept under 40 lines.
- **Q4 · Claude status line.** Replace the current broken `node ~/.claude/statusline.js` (its target `/fcm/scripts/statusline.js` is missing)? Keep the ponytail badge on HUD line 2? Recommended: yes to both.
- **Q5 · Scope outside the repo.** Workers T-03, T-04, T-06 and T-07 write to `~/.ai-voice`, `~/.claude`, `~/.gemini`, `~/.codex`, which is outside AGENTS.md Ownership. Needs the user's explicit OK.

## 3. DB / API
No DB, no migrations. Contracts:
- `autofill.py [TEXT | -]` → stdout: cleaned text, then optionally a blank line and `[Resolved Context]\n- <path> (<score>)` lines (max 5). Exit 0 always; warnings go to stderr.
- `hud.py --engine claude|agy` reads stdin JSON → exactly 2 lines on stdout, exit 0 always. `AI_VOICE_HUD_CAPTURE=1` also writes the raw payload to `~/.ai-voice/cache/last-<engine>.json`.
- Backups: before editing any home file, copy it to `~/.ai-voice/backups/<YYYYmmdd-HHMMSS>/<path relative to ~>`. Restore = `cp -a ~/.ai-voice/backups/<ts>/. ~/` for every `<ts>`, **newest first, oldest last** (a file backed up twice must end at its oldest copy). Corrected 2026-11-20 during T-08.

## 4. Tickets & phases
Paths assume Q1 = B (`core/voice/`). Workers are named `<role>-<task>-<ticket>` with `--label task=cross-cli-voice-autofill-and-jarvis-hud` (AGENTS.md §3).

### Phase 0 · Setup
## T-00 · Worktree + home re-check
Layer: Git · Depends: none · Worker: git-sync
- [ ] Create the worktree/branch per Q2. Record branch + SHA in `00-snapshot.md`.
- [ ] Re-check the home state table in `00-snapshot.md`. Flag any drift.
Acceptance: branch exists off `master` @ recorded SHA; `feat/skill-hardening` tree untouched (`git -C <main> status` unchanged).

### Phase 1 · Voice core
## T-01 · Vocabulary + rules
Layer: Config · Depends: T-00
- [ ] `core/voice/vocabulary.json`: `phonetic_fixes` (seed with the pairs already in `voice_prompt.py:47` + kit terms: herdr, agy, Codex, pytest, Vitest, Fastify), `acronyms_and_names`, `prompt_shorthands`, `fillers`.
- [ ] `core/voice/RULES.md` (≤ 40 lines): treat dictated input as noisy; strip fillers; apply vocabulary; prefer `[Resolved Context]` paths; **restate and confirm any destructive command** before running it; never invent paths.
Acceptance: JSON loads with `json.load`; RULES.md ≤ 40 lines; no duplicate keys.
Files: `core/voice/vocabulary.json`, `core/voice/RULES.md` — create

## T-02 · `autofill.py` + tests
Layer: Script · Depends: T-01
- [ ] Python 3 stdlib, `chmod +x`. Load vocabulary (fallback: pass the text through, warn on stderr). Whole-word, case-insensitive replacements that skip backticked spans. Strip fillers.
- [ ] Candidate files: `git ls-files` when inside a repo, else a walk that skips `.git`/`node_modules`/`.venv`. Depth ≤ 4, cap 5000 files. Fuzzy match spoken tokens against basenames/stems with `difflib`. Top 5 above a threshold go into `[Resolved Context]`.
- [ ] `scripts/test_autofill.py`: replacements, backtick preservation, fillers, missing vocab, no-repo, no-match → no block, acceptance example from 01 §AC1.
Acceptance: `python3 -m unittest scripts/test_autofill.py` passes; runs in < 300 ms on this repo (time it); repo check commands pass.
Files: `core/voice/autofill.py`, `scripts/test_autofill.py` — create

### Phase 2 · CLI wiring (T-03 ∥ T-04)
## T-03 · Install `~/.ai-voice` + `/v` skill in 3 engines
Layer: Home config · Depends: T-02
- [ ] Copy `core/voice/*` → `~/.ai-voice/` (no tests).
- [ ] One `core/voice/SKILL.md` (`name: v`) that tells the agent to run `python3 ~/.ai-voice/autofill.py "<args>"` and act on the cleaned output under RULES.md. Install it to `~/.claude/skills/v/`, `~/.gemini/config/skills/v/` and `~/.codex/skills/v/` (copy; a symlink only if the engine is verified to follow it).
- [ ] Verify invocation in each engine and record the exact syntax (Codex `/v` vs `$v`) in the handoff, with captured terminal output.
Acceptance: the skill is listed and runs in all 3 engines; evidence in the handoff.
Files: `core/voice/SKILL.md` — create; 3 home skill dirs — create

## T-04 · Always-on rules wiring (if Q3 = always-on)
Layer: Home config · Depends: T-01 · Parallel with T-03
- [ ] Back up the targets first (§3).
- [ ] `~/.claude/CLAUDE.md`: create it with `@~/.ai-voice/RULES.md`.
- [ ] `~/.gemini/config/GEMINI.md`: **append** a marked block (`<!-- ai-voice:begin -->…<!-- ai-voice:end -->`). Use `@~/.ai-voice/RULES.md` if agy import is verified, else a pointer to read it. Idempotent.
- [ ] `~/.codex/AGENTS.md` (currently empty): the same marked block.
Acceptance: `head -52` of GEMINI.md is byte-identical to the backup; re-running adds nothing; each engine shows the rules in a fresh session (evidence in handoff).

### Phase 3 · HUD (T-05 can start right after T-00; T-07 ∥ anything)
## T-05 · `hud.py` renderer + tests
Layer: Script · Depends: T-00
- [ ] First capture real payloads (Claude: temporarily run `cat > /tmp/...` as the statusLine command, or use `AI_VOICE_HUD_CAPTURE`; agy: same). Save sanitized fixtures to `scripts/fixtures/hud/`. **No guessing field names.**
- [ ] `core/voice/hud.py`: stdlib. Adapters map each payload to `{model, repo, branch, ctx%, 5h%, wk%}`. Shared `bar(pct)` → 10 blocks, green < 60 ≤ amber < 85 ≤ red. Missing value → `--`. Git branch via `git rev-parse` with a 0.5 s timeout when the payload has none. Ponytail badge appended if `~/.claude/.ponytail-active` exists (Q4). Exit 0 on any exception.
- [ ] `scripts/test_hud.py`: both fixtures, empty `{}`, garbage stdin, clamping, exactly 2 lines.
Acceptance: tests pass; median of 20 runs < 50 ms.
Files: `core/voice/hud.py`, `scripts/test_hud.py`, `scripts/fixtures/hud/*.json` — create

## T-06 · Wire HUD into Claude + agy
Layer: Home config · Depends: T-05, T-03 (needs `~/.ai-voice/hud.py`)
- [ ] Back up both `settings.json` files. Set `statusLine` = `{"type":"command","command":"python3 ~/.ai-voice/hud.py --engine claude"}` (agy: same shape, plus `stack_with_default` per user preference, default false). Edit by load → merge → dump; every other key unchanged (diff the key sets).
Acceptance: both files parse; only `statusLine` differs from the backup; HUD visible in each CLI (screenshot or capture).

## T-07 · Codex native status line
Layer: Home config · Depends: T-00 · Parallel
- [ ] Back up `~/.codex/config.toml`; add `status_line = ["model-with-reasoning","git-branch","context-used","five-hour-limit","weekly-limit"]` **inside the existing `[tui]` table**.
Acceptance: `python3 -c "import tomllib;tomllib.load(open(...,'rb'))"` passes; exactly one `[tui]`; items visible in Codex.

### Phase 4 · Docs + verification
## T-08 · Cheat sheet
Layer: Docs · Depends: T-03, T-06, T-07
- [ ] `core/voice/CHEATSHEET.md` (copied to `~/.ai-voice/`): `/v` usage per engine, top vocabulary entries, HUD legend, restore command.
## T-09 · End-to-end QA
Layer: QA · Depends: T-08 · Worker: qa
- [ ] Run every acceptance criterion in `01` §Acceptance against the live engines: 3 messy dictation samples through `/v` per engine, HUD screenshot per engine, GEMINI.md integrity diff, restore dry-run into a temp `$HOME`. → `e2e-verification.md`.

Order & parallelism: T-00 → {T-01 → T-02 → T-03 ∥ T-04} ∥ {T-05 → T-06} ∥ T-07 → T-08 → T-09. Each dev ticket gets a reviewer pass (`code-review-and-quality`) before DONE.

## 5. Risks · pre-mortem · rollback
| Risk | Mitigation |
|---|---|
| Malformed settings edit stops a CLI from starting | backup first; load → merge → dump; parse-check after; restore one-liner |
| GEMINI.md Herdr rules damaged | append-only marked block; byte-diff of first 52 lines in acceptance |
| Status line slow or crashing makes the TUI lag | stdlib, no network, git timeout, exit 0 always, timed in acceptance |
| Payload field names differ from docs (esp. `rate_limits`, agy `quota`) | T-05 captures real payloads first; fixtures drive tests |
| Fuzzy match resolves the wrong file and the agent edits it | `[Resolved Context]` shows a score; RULES.md says confirm when the score is low; never auto-edit |
| Dictated destructive command gets executed | RULES.md + SKILL.md: restate and confirm destructive intents |
| Always-on rules bloat context | RULES.md ≤ 40 lines (Q3 can switch to `/v`-only) |
| Copy in `~/.ai-voice` drifts from repo | T-03 copy is re-runnable; follow-up: symlink once on `master` |

**Rollback:** `cp -a ~/.ai-voice/backups/<ts>/. ~/`, then `rm -rf ~/.ai-voice ~/.claude/skills/v ~/.gemini/config/skills/v ~/.codex/skills/v` (the delete is confirmed with the user first). Repo side: drop the feature branch/worktree.

## 6. Expected files & workers
Repo (Q1 = B): `core/voice/{vocabulary.json,RULES.md,autofill.py,hud.py,SKILL.md,CHEATSHEET.md}`, `scripts/{test_autofill.py,test_hud.py}`, `scripts/fixtures/hud/*.json`.
Home: `~/.ai-voice/*`, `~/.claude/{CLAUDE.md,settings.json,skills/v/}`, `~/.gemini/config/{GEMINI.md,skills/v/}`, `~/.gemini/antigravity-cli/settings.json`, `~/.codex/{AGENTS.md,config.toml,skills/v/}`.
Workers: 1 × git-sync (T-00), developers per ticket (max 2 in parallel, never on the same file), 1 reviewer per dev ticket, 1 qa (T-09).
