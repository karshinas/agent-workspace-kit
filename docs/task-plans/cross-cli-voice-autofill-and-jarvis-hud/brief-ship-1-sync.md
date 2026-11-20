# Brief — Ship step 1 · Sync with origin/master + commit plan docs — worker `gitsync-voicehud-ship`

User approved sign-off via PM t127 (commit the plan folder, add tests to check commands, push + PR). **This step does NOT push.**

1. **Workspace:** worktree `/home/adroitminds/agent-workspace-kit-voice` (branch `feature/cross-cli-voice-autofill-and-jarvis-hud`). Plan folder (source): `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read its PROGRESS.md CHECKPOINT + CONVERGENCE sections.
2. **Task:**
   - [ ] `git -C <worktree> status --short` must be empty. `git fetch origin`.
   - [ ] Merge `origin/master` into the feature branch **with hooks disabled**: `git -c core.hooksPath=/dev/null merge --no-ff origin/master -m "Merge origin/master into feature/cross-cli-voice-autofill-and-jarvis-hud"`. The shared hooks hard-code the main checkout and would rewrite the *other task's* uncommitted codebase-map files there. The Tech Lead's dry run showed no conflicts; if any appear, stop and report (`git merge --abort`).
   - [ ] Run in the worktree: `python3 scripts/test_bootstrap.py`, `python3 scripts/test_map_workspace.py`, plus every other check command now listed in the merged `AGENTS.md` §1, and `python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py`. All must pass.
   - [ ] Copy the plan folder into the worktree: `mkdir -p docs/task-plans && cp -a /home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud docs/task-plans/`. **Only this folder** (the other task-plan folders belong to other tasks). Check it contains no emails/tokens: `grep -rnE "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}" docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud | grep -v noreply@anthropic` must be empty.
   - [ ] Commit only that folder: `git add docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud && git commit --no-verify -m "docs(task-plans): add plan, reviews and QA evidence for cross-cli-voice-autofill-and-jarvis-hud" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`. Check with `git show --stat HEAD` that only that folder is in it.
   - [ ] Confirm the main checkout is untouched: `git -C /home/adroitminds/agent-workspace-kit status --short` before vs after (save "before" first), identical.
3. **Inputs:** `handoff-gitsync-voicehud-t00.md`.
4. **Code pointers:** none.
5. **Output:** `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/handoff-gitsync-voicehud-ship.md` with the merge SHA, check outputs, the commit stat and the main-checkout status diff.
6. **Done when:** merge done without conflicts, all checks pass, the docs commit holds only the plan folder, and the main checkout is unchanged.
7. **Scope:** git operations in the worktree plus that one folder copy. **No push, no PR, no force, no rebase.** Never touch the main checkout's branch, index or files.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "gitsync-voicehud-ship: <status>"`.
