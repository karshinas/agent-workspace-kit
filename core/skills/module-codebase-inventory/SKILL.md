---
name: module-codebase-inventory
description: Maps every file that belongs to a functional module or submodule (e.g. billing, people/members) — route pages, components and their children (modals, tables, forms), API client files, hooks, backend routes/handlers and DB schemas — by tracing names and imports, and writes one inventory table. Use before planning a change to an existing module, before a module-wide review, or when tracing UI → API → DB for a bug.
---

# Module Codebase Inventory

Goal: a complete list of files for `<module>` (or `<module>/<sub>`) so that no child component, hook or backend route gets missed. Read the layout from the repo, not from assumptions.

## 1. Start from the codebase map

```bash
python3 .agents/skills/codebase-map/scripts/map_workspace.py . --module <module>
```

This gives the files grouped by layer, plus each endpoint and the backend route that serves it. Treat it as the seed list, then use steps 2–3 to find what name matching misses: children with other names, shared hooks, services. With no map, learn the layout yourself:

```bash
git ls-files | sed 's|/[^/]*$||' | sort -u | head -80   # folder structure
```

Identify where each layer lives: routes/pages, components, API clients, hooks/stores, backend routes/handlers, services, DB schemas, migrations, tests. Note it at the top of the inventory.

## 2. Collect by name

Build a keyword set from the module name, its singular/plural forms and the domain synonyms you see (`members` → member, resident, household). Then:

```bash
git ls-files | grep -iE '<kw1>|<kw2>|<kw3>'
git grep -liE '<kw1>|<kw2>' -- <src-dirs>   # files that mention the module
```

## 3. Follow imports (this finds what name matching misses)

From each route/page, follow its imports down: components → children → hooks → API client. From each API client, take the endpoint paths (`/api/...`) and find the backend route that serves each one, then its service, then the schemas/tables it queries. Stop at shared library code (`ui/`, `lib/` utilities); list it once as "shared".

## 4. Output

Write `docs/reviews/<module>/00-inventory.md` (or show it in chat if asked):

| Layer | File | Lines | Used by / calls | Notes |
|---|---|---|---|---|
| Route | `app/members/page.tsx` | 120 | `MembersTable` | |
| Component | `components/members/MemberFormModal.tsx` | 410 | `useMembers`, `members-api` | >300 lines |
| API client | `lib/members-api.ts` | | `GET /api/v1/members` | |
| Backend route | `routes/members/index.ts` | | `members-service` | |
| Schema | `db/schema/members.ts` | | table `members` | |

End with: file counts per layer, files over 300 lines, and endpoints with no backend match (likely mocks).
