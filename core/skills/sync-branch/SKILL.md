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
3. **Clean up upon completion/merge:**
   ```bash
   git worktree remove .worktrees/<task>
   ```

**Stop and report, don't resolve**, when:
- two branches added migrations with the same number (`migration-numbering`),
- the conflict touches a schema, an API shape or auth config,
- you can't be certain which side is correct.

## 3. After a clean merge

`git stash pop` if you stashed (a conflict on pop → stop and report). Run the project's check commands.

## 4. Report

Clean or conflicted (and how it was resolved) · whether the branch is already pushed · check results. **Never push, never force-push, never push to `<base>` or `main`.**
