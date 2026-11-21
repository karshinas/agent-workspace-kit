---
name: sync-branch
description: Safely creates or syncs a feature branch with the base branch (from AGENTS.md Project facts). Inspects the dirty tree first, preserves uncommitted work, merges, stops on conflicts that need a product/schema decision, and runs checks. Never pushes. Use for "sync with <base>", "update my branch", "start a branch for <task>".
---

# Sync branch

`<base>` = base branch from `AGENTS.md` → Project facts. Run in each repo/app the task touches.

## 1. State

```bash
git status --short
git fetch origin <base>
git log --oneline origin/<base>..HEAD   # ahead
git log --oneline HEAD..origin/<base>   # behind
```

Dirty tree → `git stash push -u -m "sync-<branch>"` and note the stash ref.

## 2. New branch, or sync

- **New task (isolated/single task):** `git checkout -b feature/<task> origin/<base>` (if `feature/<task>` already exists, ask before reusing or resetting it).
- **Sync:** `git merge origin/<base>`. Use merge, not rebase, on a branch that's already pushed, unless the team says otherwise.

### 2b. Parallel Tasks: Worktree Isolation (Mandatory when multiple tasks run concurrently)

When multiple sessions or tasks run simultaneously, **never switch branches in the main working tree**, as this disrupts other active terminals. Use a Git Worktree to provide a fully isolated working directory:

1. **Create Worktree:**
   ```bash
   git worktree add .worktrees/<task> -b feature/<task> origin/<base>
   ```
2. **Execute within Worktree:** Set `--cwd <repo>/.worktrees/<task>` for all Herdr worker terminals (`lead-<task>`, `dev-<task>-Txx`, etc.).
3. **Clean up upon completion/merge:** follow the Worktree Removal subsection below.

**Stop and report, don't resolve**, when:
- two branches added migrations with the same number (`migration-numbering`),
- the conflict touches a schema, an API shape or auth config,
- you can't be certain which side is correct.

### Worktree Removal

Run from the main repo root, after every terminal of the task is gone.

1. `hc ls --label task=<task>`: no live terminal other than you has its `cwd` inside `.worktrees/<task>`. Otherwise stop.
2. `git -C .worktrees/<task> status --porcelain --ignored` is empty. If anything is listed (especially `docs/task-plans/`), stop and report it. Never delete it (`git worktree remove` silently deletes ignored files).
3. `git -C .worktrees/<task> fetch --prune`, then `git -C .worktrees/<task> log HEAD --not --remotes` prints nothing. If it prints commits (a squash-merged PR does: the user decides, never `-D`), or the command errors, stop and report.
4. `git worktree remove .worktrees/<task>` (never `--force`), then `git worktree prune`, then `git worktree list`.
5. Only after the user reports the PR merged: `git branch -d feature/<task>` (never `-D`). If it refuses (`not fully merged`: the merge is not in your current HEAD, e.g. a squash merge or a stale local `<base>`), stop and report. Never switch branches in the main checkout to make it pass.

## 3. After a clean merge

`git stash pop` if you stashed (a conflict on pop → stop and report). Run the project's check commands.

## 4. Report

Clean or conflicted (and how it was resolved) · whether the branch is already pushed · check results. **Never push, never force-push, never push to `<base>` or `main`.**
