---
name: sync-branch
description: Safely sync the current feature branch with origin/development. Inspects dirty trees and existing branches first, preserves uncommitted work, stops on conflicts needing a decision.
---

# Sync branch with origin/development

## 1. Check state

```bash
cd <frontend|backend>
git status
git log --oneline origin/development..HEAD   # commits ahead
git log --oneline HEAD..origin/development   # commits behind
```

If uncommitted work exists: `git stash -u` before continuing. Note the stash ref.

## 2. Fetch

```bash
git fetch origin development
```

## 3. Merge

This project uses **merge commits** when syncing feature branches with `development` (squash merges happen only on main via PRs, which the human controls):

```bash
git merge origin/development
```

**Stop and report if:**
- There are migration conflicts (two branches added migrations with the same number)
- The conflict involves a schema change, API shape, or auth config
- You cannot resolve the conflict with certainty about the correct outcome

These require a product, schema, or architecture decision — do not guess.

## 4. After clean merge

Pop stash if you stashed: `git stash pop`

Run the relevant checks to confirm nothing broke:
- Frontend: `pnpm lint && pnpm typecheck`
- Backend: `pnpm lint && pnpm typecheck && pnpm test`

## 5. Report

Tell the human:
- Whether the merge was clean or had conflicts (and how they were resolved)
- Whether the branch was already pushed remotely (they handle any push)
- Check results

**Never force push yourself. Never push to development or main.**
