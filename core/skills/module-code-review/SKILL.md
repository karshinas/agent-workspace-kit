---
name: module-code-review
description: Generates a prioritized, structured code review and optimization plan across any module or submodule (e.g. people/block, people/members, finance). Combines project Rule Book constraints (CLAUDE.md, AGENTS.md), 5-axis code quality audits, code simplification refactoring, and performance/bottleneck optimization.
---

# Module Code Review & Optimization Planner

## Overview

High-velocity engineering teams require a consistent, multi-layered review standard before code converges to production. The **`module-code-review`** skill acts as an automated architect and technical review planner. It leverages [`module-codebase-inventory`](file:///fcm/.agents/skills/module-codebase-inventory/SKILL.md) to discover the scoped files (Pages, Components, API Clients, Hooks, Backend Routes, DB Schemas), and then analyzes them against four foundational pillars:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   MODULE CODE REVIEW & AUDIT PILLARS                   │
├──────────────────┬─────────────────┬──────────────────┬────────────────┤
│   1. RULE BOOK   │  2. QUALITY &   │ 3. SIMPLIFY &    │ 4. PERFORMANCE │
│    CONSTRAINTS   │   CORRECTNESS   │  COGNITIVE LOAD  │  OPTIMIZATION  │
├──────────────────┼─────────────────┼──────────────────┼────────────────┤
│ • Static Export  │ • Spec match    │ • Guard clauses  │ • Re-renders   │
│ • Hydration safe │ • Zod contracts │ • Flat nesting   │ • N+1 queries  │
│ • App isolation  │ • Edge cases    │ • Subcomponents  │ • Pagination   │
│ • Multi-tenancy  │ • PII KMS crypt │ • Dead code elimination │ • Bundle split │
└──────────────────┴─────────────────┴──────────────────┴────────────────┘
```

---

## When to Use

- When planning a code review for an entire domain (e.g. `people`) or a specific sub-domain slice (e.g. `people/block`, `people/members`, `people/staff`).
- When refactoring legacy screens that have accumulated excessive complexity or deep nesting.
- Prior to creating a Pull Request to ensure pre-commit convergence gates pass.
- In multi-agent terminal workflows: dispatched to the `code-reviewer` agent to generate `review-T-xx.md`.

---

## Fast CLI Execution

Run the built-in review planner utility from anywhere in the repository:

### 1. Review a Specific Submodule (Recommended)
```bash
python3 /fcm/.agents/skills/module-code-review/scripts/review-planner.py people/block
# or
python3 /fcm/.agents/skills/module-code-review/scripts/review-planner.py people/members
```

### 2. Review an Entire Module
```bash
python3 /fcm/.agents/skills/module-code-review/scripts/review-planner.py people
```

---

## The Four Review Dimensions

### Dimension 1: Rule Book Hard Gates
Derived directly from [`frontend/CLAUDE.md`](file:///fcm/frontend/CLAUDE.md), [`backend/CLAUDE.md`](file:///fcm/backend/CLAUDE.md), and [`AGENTS.md`](file:///fcm/AGENTS.md):
- **Static Export Conformance**: `output: 'export'` rules out dynamic Next.js `[id]` route segments, server actions, and middleware. Detail screens must use `/view/?id=...` with `get*Href` navigation helpers.
- **Hydration Safety**: Pre-rendered HTML at build time forbids reading `window`, `localStorage`, or `new Date()` directly in render scope. `useSearchParams` must sit inside a `<Suspense>` boundary.
- **App Boundary Isolation**: `apps/company` and `apps/admin` must never import each other; all shared code belongs in `@fm/ui` or `@fm/config`.
- **Backend Multi-Tenancy**: All Property DB operations must be scoped with `withTenantContext` and RLS `app.current_association_id`.
- **Sensitive Field Security**: PII, PAN, GST, bank details, and tokens must use `packages/security` (KMS field encryption) and must never appear in plaintext logs.

### Dimension 2: Code Review & Quality Gates
Derived from [`code-review-and-quality`](file:///fcm/agent-skills/skills/code-review-and-quality/SKILL.md):
- **Correctness & Spec Conformance**: Empty states, loading skeletons, error toasts, and error boundaries are accounted for.
- **Contract Enforcement**: Frontend forms (React Hook Form + Zod 4) strictly align with Fastify route Zod schemas.
- **Type Safety**: Zero unsafe `any` casts; strict TypeScript typing across API handlers and UI hooks.

### Dimension 3: Code Simplification & Readability
Derived from [`code-simplification`](file:///fcm/agent-skills/skills/code-simplification/SKILL.md):
- **Guard Clauses**: Deeply nested `if/else` ladders (≥4 indent levels) flattened into early returns.
- **Component Decomposition**: Complex monolithic components (>300 lines) decomposed into focused child modals, row components, or custom hooks.
- **Behavior Preservation**: Simplifications must maintain 100% identical runtime behavior, inputs, outputs, and side effects.
- **Cognitive Load Benchmark**: *"Would a new engineer understand this faster than the original?"*

### Dimension 4: Performance & Bottleneck Prevention
Derived from [`performance-optimization`](file:///fcm/agent-skills/skills/performance-optimization/SKILL.md):
- **React Re-render Budget**: Stable object/callback references (`useCallback`, `useMemo` where measured, hoisting static objects out of render).
- **Backend N+1 Query Elimination**: Zero database `await` calls inside loops or `.map()`; batch fetch using joins or `inArray`.
- **Unbounded Queries**: Every list query has explicit pagination `limit` and `offset` / cursor.
- **Bundle & Code Splitting**: Heavy dialogs or client parsers (e.g. XLSX/CSV importers) lazy-loaded via dynamic imports.
