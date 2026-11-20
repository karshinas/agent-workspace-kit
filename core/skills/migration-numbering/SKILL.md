---
name: migration-numbering
description: Validates migration numbering on the current branch against the base branch — duplicate numbers, gaps, and which branch-only migrations are safe to renumber. Works for any numbered-file migration tool (Drizzle, Prisma, Knex, Flyway, Alembic revisions, etc.). Use when validating migration numbering before committing a migration, before a PR, or when sync-branch reports a migration conflict.
---

# Migration Numbering Check

Migration folders and the base branch come from `AGENTS.md` → Project facts. Run this for each folder.

## 1. Compare with the base branch

```bash
git fetch origin <base>
git ls-tree --name-only origin/<base> <migrations-dir>/ | xargs -n1 basename | sort > /tmp/base.txt
ls <migrations-dir> | sort > /tmp/local.txt
comm -13 /tmp/base.txt /tmp/local.txt   # migrations only on this branch
```

A branch-only migration whose numeric prefix also exists on the base branch is a **conflict**. Report it; don't auto-resolve.

## 2. Sequence

```bash
ls <migrations-dir> | grep -oE '^[0-9]+' | sort -n | uniq -c | awk '$1>1{print "duplicate:",$2}'
```

Then check for gaps in the sorted list. Timestamp-named migrations (e.g. Prisma, Rails) can't gap; only check for clashes there.

## 3. Renumbering

Rename only migrations that (1) exist only on this branch and (2) were never applied to a shared or persistent database. Unsure whether one was applied → **stop and ask**. Renumbering also means updating the tool's journal/snapshot files (e.g. Drizzle `meta/_journal.json`).

## Report (per folder)

Highest number on the base branch · new migrations on this branch · conflicts / gaps · **safe to merge: yes / no (why)**.
