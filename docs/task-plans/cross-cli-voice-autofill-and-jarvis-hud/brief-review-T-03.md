# Brief — Review T-03 — worker `rev-voicehud-t03`

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `brief-T-03.md`, `handoff-dev-voicehud-t03.md`, `review-T-04.md` (its follow-ups for T-03), the PROGRESS.md CHECKPOINT section. Code: worktree `/home/adroitminds/agent-workspace-kit-voice` (untracked: `core/voice/SKILL.md`, `core/voice/install.py`, `scripts/test_install.py`).
2. **Task:** `code-review-and-quality` + `code-simplification` on the three files:
   - [ ] `install.py`: idempotency, backup-before-write (and none when content is unchanged), block replace vs append, the absolute GEMINI path generated from `$HOME` plus a target-exists check (review-T-04 follow-up), Codex inline content stays in sync when RULES.md changes, `HOME` honoured, never touches `settings.json`/`config.toml`, behaviour when a target dir is missing, file modes (scripts `+x`; don't loosen `~/.codex/AGENTS.md` perms).
   - [ ] `SKILL.md`: clear, short, safe (no acting on raw text; the destructive guard is referenced).
   - [ ] `test_install.py`: covers the brief's cases; temp HOME only (it **must never** touch the real `~`).
   - [ ] Run in the worktree: `python3 -m unittest scripts/test_install.py`, `python3 scripts/test_bootstrap.py`, `python3 scripts/test_map_workspace.py`. You may run `python3 core/voice/install.py` **only with `HOME=<tempdir>`**.
3. **Inputs:** `handoff-dev-voicehud-t03.md`.
4. **Code pointers:** files above; installed copies under `~/.ai-voice/`, `~/.{claude,codex}/skills/v/`, `~/.gemini/config/skills/v/` (read-only).
5. **Output:** `review-T-03.md`: `APPROVE` | `CHANGES REQUESTED`, findings with file:line, pasted check output.
6. **Done when:** the review is written and the checks have actually run.
7. **Scope:** read-only on code and the real home dir. Write only `review-T-03.md` and temp dirs.

When finished, run `hc send t128 "rev-voicehud-t03: <verdict>"`.
