# Brief — T-00 · Worktree + home re-check — worker `gitsync-voicehud-t00`

1. **Workspace:** `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `00-snapshot.md` and `03-implementation-plan.md` §2 Q2 + §4 T-00.
2. **Task:**
   - [ ] In `/home/adroitminds/agent-workspace-kit` run `git status --short > /tmp/voicehud-main-status-before.txt` (to prove later that the main tree was left alone).
   - [ ] `git worktree add ../agent-workspace-kit-voice -b feature/cross-cli-voice-autofill-and-jarvis-hud master`. **Do not stash, checkout, reset or commit anything in the main checkout** (it holds another task's uncommitted `feat/skill-hardening` work).
   - [ ] In the new worktree: record `git rev-parse HEAD` and the branch name.
   - [ ] Re-check every row of the "Home-directory state" table in `00-snapshot.md` (`ls`/read only, **no writes** to any home file). Note any drift.
   - [ ] Run `git status --short` in the main checkout again and diff it against the "before" file. It must be identical.
3. **Inputs:** `00-snapshot.md` (no prior handoffs).
4. **Code pointers:** none (git only). Base branch `master` @ `d9e056c`.
5. **Output:** `docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/handoff-gitsync-voicehud-t00.md` in the **main checkout's** docs folder (herdr-protocol §3 format), including worktree path, branch, SHA, home re-check results and the status diff output.
6. **Done when:** worktree exists at `/home/adroitminds/agent-workspace-kit-voice` on `feature/cross-cli-voice-autofill-and-jarvis-hud`, branched from `master`; main checkout `git status` unchanged; handoff written.
7. **Scope:** may run `git worktree add` and read-only commands. May write only the handoff file. Must NOT modify the main checkout's branch or index, push, or touch any file under `~/.claude`, `~/.gemini`, `~/.codex` or `~/.ai-voice`.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "gitsync-voicehud-t00: <status>"`.
