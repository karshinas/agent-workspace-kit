# Brief — Review T-04 — worker `rev-voicehud-t01-t05`

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `brief-T-04.md`, `handoff-dev-voicehud-t04.md`, the PROGRESS.md T-04 run-log entry (Lead decision: T-03 will inline RULES.md into the Codex block, so don't re-flag the shallow Codex pointer).
2. **Task:** review the home-config changes, read-only:
   - [ ] `~/.claude/CLAUDE.md`, the appended block in `~/.gemini/config/GEMINI.md`, `~/.codex/AGENTS.md`. Correct markers; one block each; no stray whitespace changes.
   - [ ] `diff <(head -n 54 ~/.gemini/config/GEMINI.md) ~/.ai-voice/backups/20261120-214913/.gemini/config/GEMINI.md` is empty (the Herdr rules are untouched).
   - [ ] Backups are complete (every pre-existing file is backed up; CLAUDE.md was absent). `cp -a ~/.ai-voice/backups/20261120-214913/. <tempdir>/` works as a restore dry run into a temp dir (**not** into `~`).
   - [ ] `cmp` of `~/.ai-voice/RULES.md` and `vocabulary.json` against the worktree `core/voice/` copies.
   - [ ] Is the agy secret-word evidence convincing? Any risk that the absolute path breaks when the kit runs on another machine (T-03's installer will generate it from `$HOME`)?
3. **Inputs:** `handoff-dev-voicehud-t04.md`.
4. **Code pointers:** files above; `/tmp/voicehud-t04/wire.py` (block-edit procedure).
5. **Output:** `review-T-04.md` with an `APPROVE` | `CHANGES REQUESTED` verdict, findings and pasted command output.
6. **Done when:** the review file is written and the commands have actually run.
7. **Scope:** read-only everywhere except `review-T-04.md` and a temp dir for the restore dry run. Never write to `~`.

When finished, run `hc send t128 "rev-voicehud-t01-t05: T-04 <verdict>"`.
