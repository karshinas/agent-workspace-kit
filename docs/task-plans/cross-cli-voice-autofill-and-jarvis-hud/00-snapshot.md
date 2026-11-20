# 00 · Snapshot — cross-cli-voice-autofill-and-jarvis-hud

Taken: 2026-11-20 by Tech Lead (terminal t128). PM: t127.

## Repo state
- Current branch: `feat/skill-hardening` @ `73dec10` — **dirty** (14 modified files + untracked `evals/`, `scripts/run_skill_evals.py`, `scripts/test_behavioural_evals.py`). That work belongs to another task; this task must not touch or stash it.
- Base branch: `master` @ `d9e056c` (2026-11-20 16:00 +0530).
- Worktrees: only the main checkout.
- Feature branch: **not created yet** (deliberate — see below). Stash ref: none.

### Why no `git-sync` branch yet
DDD Step 0 says branch via `git-sync`/`sync-branch`, which stashes dirty work. Stashing another task's in-flight changes risks breaking it. Also, whether this task changes repo files at all depends on open question Q1 in `03-implementation-plan.md`. Proposed once Q1 is answered: `git worktree add ../agent-workspace-kit-voice -b feature/cross-cli-voice-autofill-and-jarvis-hud master`, which needs no stash and leaves the other task alone. That is a git action, so it waits for the "go".

## Home-directory state (the real targets), verified 2026-11-20
| Path | State |
|---|---|
| `~/.ai-voice/` | absent |
| `~/.claude/` | present. `settings.json` has `statusLine = node ~/.claude/statusline.js`, but `statusline.js` → `/fcm/scripts/statusline.js` is a **broken symlink** (`/fcm` does not exist). `voice: {enabled: true, mode: hold}`. No `CLAUDE.md`, no `commands/`. `skills/` holds `synced/`. `ponytail-statusline.sh` exists (plugin badge). |
| `~/.gemini/config/GEMINI.md` | 52 lines of Herdr orchestration rules. **Must not be overwritten.** |
| `~/.gemini/antigravity-cli/settings.json` | keys: `allowNonWorkspaceAccess, colorScheme, model, permissions, trustedWorkspaces`. No `statusLine`. |
| `~/.codex/` | present. `AGENTS.md` is **empty (0 bytes)**. `config.toml` already has a `[tui]` table (`screen_reader_detection_done = true`). `skills/` holds only `.system/`. No `prompts/`. |
| Engines | `agy` 1.5.13, `codex-cli` 0.171.0, Claude Code (this session). |

All findings in 01/02/03 refer to this snapshot. If home configs change before execution, T-00 re-checks them.

## Pre-existing files in this folder
`01/02/03` and `PROGRESS.md` existed before this snapshot (untracked, written 21:01). `PROGRESS.md` claimed "APPROVED / READY FOR EXECUTION", and nothing on disk shows a user approval. `02` claimed `~/.claude/` and `~/.codex/` did not exist; both do. All four were rewritten from verified evidence, and `PROGRESS.md` is reset to awaiting approval.
