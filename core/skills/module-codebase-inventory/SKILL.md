---
name: module-codebase-inventory
description: Scans, maps, and indexes all .tsx and .ts files across a functional domain/module (e.g., people, properties, finance, settings). Discovers Route pages, Parent & Child components, modals, dialogs, associated frontend API client .ts files, custom hooks, and matching backend routes and database schemas.
---

# Module Codebase Inventory

## Overview

Complex enterprise applications organize code across App Router page hierarchies (`app/(portal)/<module>/**`), colocated component systems with nested children/modals (`components/<module>/**`), shared API client layers (`lib/*-api.ts`), custom hooks (`hooks/use-*.ts`), backend service routes (`apps/admin-service/src/routes/**`), and database schemas (`packages/db-tenant/src/**`).

The **Module Codebase Inventory** skill provides an exhaustive mapping of all `.tsx` and `.ts` files belonging to any given domain/module. It connects the visual UI pages to their child components, and traces import links to pinpoint the exact `.ts` API clients and backend contracts backing them.

---

## When to Use

- When planning a new feature or refactor on an existing module (e.g., `people`, `properties`, `finance`).
- When conducting code reviews or quality audits to ensure no child components or API clients are overlooked.
- When you need to understand the full component hierarchy (e.g. modals, tables, forms, cards) for a given screen.
- When investigating API integration issues and needing to trace from UI `.tsx` to frontend `.ts` API clients to backend route handlers.

---

## Tooling & Fast CLI Execution

This skill includes an automated scanning utility located at:
`/fcm/.agents/skills/module-codebase-inventory/scripts/inventory.py`

### 1. Full Module Scan
To map an entire module with all submodules, child components, APIs, and backend routes:
```bash
python3 /fcm/.agents/skills/module-codebase-inventory/scripts/inventory.py people
```

### 2. Specific Submodule / Domain Slice (e.g. `people/block`)
You can pass submodules directly via path syntax (e.g. `people/block`, `people/members`, `people/staff`), and singular/plural forms are automatically matched:
```bash
# Path syntax (recommended):
python3 /fcm/.agents/skills/module-codebase-inventory/scripts/inventory.py people/block
# Or:
python3 /fcm/.agents/skills/module-codebase-inventory/scripts/inventory.py people/members

# Or with explicit flag:
python3 /fcm/.agents/skills/module-codebase-inventory/scripts/inventory.py people --submodule blocks
```
When scoped to a submodule, the tool automatically filters:
- **Only** the relevant Route pages (`blocks`, `blocks/import`, `blocks/view`)
- **Only** the relevant child components, modals, and tables (`UnitFormModal`, `BlockSection`, `FloorRow`, etc.)
- **Only** the relevant frontend API clients (`projects-api.ts`, `property-users-api.ts`) and hooks (`use-project-units.ts`, `use-available-units.ts`)
- **Only** matching backend Fastify routes (`routes/units/**`, `routes/projects/**`) and DB schemas (`association-units.ts`, `unit-configurations.ts`, etc.)

### 3. Machine-Readable JSON Output
To feed downstream scripts or subagents:
```bash
python3 /fcm/.agents/skills/module-codebase-inventory/scripts/inventory.py people --json
```

---

## What the Skill Extracts

1. **🌐 App Router Route Pages (`.tsx`, `.ts`)**:
   - Discovers all `page.tsx` and `layout.tsx` routes under `app/(portal)/<module>/`.
   - Identifies parameterized routes and sub-paths (e.g. `members/add/page.tsx`, `members/view/page.tsx`).

2. **🧩 Components & Children (`.tsx`)**:
   - Indexes all top-level view screens and child components under `components/<module>/`.
   - Surfaces all modals, dialogs, tables, stat cards, and form sections.

3. **🔌 Associated Frontend API Clients (`.ts`)**:
   - Parses AST/import statements in the matched components and routes.
   - Maps exact API client files under `src/lib/*-api.ts` used by the module (e.g. `community-members-api.ts`, `staff-api.ts`, `tenancies-api.ts`).

4. **⚡ Custom Hooks & Utilities (`.ts`)**:
   - Discovers custom state and query hooks under `src/hooks/use-*.ts`.
   - Discovers domain-specific utils (e.g. `units-import-parse.ts`, `occupancy-utils.ts`).

5. **🛠️ Backend API Routes & Schemas (`.ts`)**:
   - Correlates with backend Fastify route handlers under `backend/apps/admin-service/src/routes/`.
   - Identifies Drizzle ORM schema definitions under `backend/packages/db-tenant/src/`.
