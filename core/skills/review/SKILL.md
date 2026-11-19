---
name: review
description: Review the actual diff on the current branch against origin/development. Checks correctness, regressions, security, migration safety, and test coverage. Independent review — read the diff fresh, do not assume the implementation was correct.
---

# Code review

## 1. Get the diff

```bash
cd <frontend|backend>
git diff origin/development...HEAD --stat
git diff origin/development...HEAD
```

Read every changed file in full before forming any opinion.

## 2. Review checklist

**Correctness**
- Does the code do what the task asked?
- Are edge cases handled (empty lists, missing IDs, concurrent requests)?
- Are all callers of changed functions updated?

**Regressions**
- Do any changed API shapes break existing callers?
- Are removed or renamed exports still imported elsewhere?
- Do changed DB queries still respect RLS (`withTenantContext`)?

**Security**
- Is user-supplied input validated at the boundary (Zod schema on routes)?
- Are tenant IDs verified against a membership check, not just trusted?
- Are any secrets, tokens, or PII logged or returned in responses?
- Are file paths or shell commands constructed from user input? (must not be)

**Migration safety**
- Does the migration have a rollback path (or is it destructive)?
- Would it lock a table under production load? (adding NOT NULL without a default on a large table, for example)
- Is the migration number unique vs `origin/development`? (run `check-migrations` if not already done)

**Test coverage**
- Does new non-trivial logic have a test?
- Do existing tests still pass (`pnpm test`)?

**Frontend specifics**
- Are loading and error states handled in the UI?
- Are forms validated client-side (Zod + React Hook Form) and server-side?
- Does the design match `/fcm/designs/`?

## 3. Report

List findings as: **[severity] file:line — description**. Severity: `critical` / `major` / `minor` / `nit`.

State clearly: **safe to merge** or **needs changes** with the blocker.
