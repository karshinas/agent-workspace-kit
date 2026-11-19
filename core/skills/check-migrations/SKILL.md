---
name: check-migrations
description: Validate migration numbering in the current branch against origin/development. Catches duplicate or out-of-order migration numbers before a PR.
---

# Migration validation

Drizzle migrations live in two packages:
- `backend/packages/db-tenant/drizzle/` — tenant/property data
- `backend/packages/db-company/drizzle/` — company data

## Check 1: no duplicate numbers vs origin/development

```bash
cd backend
# List migration filenames on origin/development
git show origin/development:packages/db-tenant/drizzle/ 2>/dev/null | grep '\.sql$' | sort
git show origin/development:packages/db-company/drizzle/ 2>/dev/null | grep '\.sql$' | sort

# List local migration filenames
ls packages/db-tenant/drizzle/*.sql | xargs -n1 basename | sort
ls packages/db-company/drizzle/*.sql | xargs -n1 basename | sort
```

A migration that exists on both the feature branch and `origin/development` with the same leading number is a conflict. Report it; do not auto-resolve.

## Check 2: numbering is sequential

Migration files use a 4-digit prefix (`0000_`, `0001_`, …). Verify no gaps or repeats in the local list.

```bash
ls packages/db-tenant/drizzle/*.sql | xargs -n1 basename | grep -oP '^\d{4}' | sort -n
ls packages/db-company/drizzle/*.sql | xargs -n1 basename | grep -oP '^\d{4}' | sort -n
```

A gap or duplicate in the output is an error.

## Check 3: branch-only migrations are safe to rename

If renumbering is needed, only rename migrations that:
1. Exist solely on this feature branch (not on `origin/development`)
2. Have not been applied to a shared or persistent database

If unsure whether a migration was applied, **stop and ask** before renaming.

## Report

State for each package:
- Highest migration number on `origin/development`
- New migrations on this branch (numbers and names)
- Any conflicts or gaps
- Safe to merge: yes / no (with reason)
