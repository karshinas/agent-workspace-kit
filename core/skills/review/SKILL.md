---
name: review
description: Review the actual diff on the current branch against the base branch — correctness, regressions, security, migration safety, test coverage — and give a merge verdict. Independent review, so read the diff fresh and don't assume the implementation is right. Use before a PR, after a worker finishes, or when asked "review my branch". For a whole module audit use `review-driven-optimization`.
---

# Review the branch

## 1. Get the diff

```bash
git fetch origin
git diff origin/<base-branch>...HEAD --stat
git diff origin/<base-branch>...HEAD
```

`<base-branch>` comes from `AGENTS.md` → Project facts. Read every changed file in full before you form an opinion.

## 2. Review

Apply the five axes of `code-review-and-quality` (correctness, readability, architecture, security, performance). Also check these, which diffs miss most often:

- **Callers:** every caller of a changed function, export or API shape is updated; removed exports aren't imported anywhere (grep).
- **Boundaries:** user input is validated at the route/handler; tenant/org scoping is enforced, not trusted; no secrets, tokens or PII in logs or responses; no shell commands or paths built from user input.
- **Migrations:** a rollback path exists (or the change is flagged as destructive); no table lock under load (e.g. `NOT NULL` without a default on a big table); numbering is unique against the base branch (run `check-migrations`).
- **Tests:** new non-trivial logic has a test; the project's test command passes.
- **UI:** loading, empty and error states exist; forms validate on the client and the server; the screens match the design reference.

## 3. Report

One line per finding: **[critical|major|minor|nit] file:line — problem → fix**.

End with: **safe to merge** or **needs changes: <blockers>**.
