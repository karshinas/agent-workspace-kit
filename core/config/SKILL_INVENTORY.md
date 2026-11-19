# FCM Skill Inventory & Agent Routing Directory

> **Agent Instruction:** This document is the single source of truth for **all `SKILL.md` files throughout the entire project**. Any agent (PM, Tech Lead, Developer, Reviewer, QA) should consult this document to determine which skill to invoke, what context is required, and what deliverables to produce.

---

## Architecture at a Glance

Our repository organizes skills into 4 distinct layers:

```
┌────────────────────────────────────────────────────────────────────────┐
│ TIER 0: Pre-Code & Product Strategy (Workspace Root)                   │
│ Transform raw ideas, PRDs, and Figma designs into actionable specs     │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 1: Herdr Multi-Agent Orchestration (Workspace Root)               │
│ Autonomous multi-agent development, code audits, and branch lifecycles │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 2: Specialized Repo Implementation (frontend/ & backend/)         │
│ Framework-specific development: Next.js 16/React 19 & Fastify/Drizzle  │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 3: Universal Engineering Craftsmanship (/fcm/agent-skills)        │
│ Industry-standard quality gates: TDD, simplification, security, perf   │
└────────────────────────────────────────────────────────────────────────┘
```

---

## Complete Skills Directory Across the Entire Project

### Tier 0: Pre-Code & Product Strategy (Root: `.claude/skills/` & `.agents/skills/`)

| Skill | Primary Job | Triggers / When to Use | Output Artifacts |
| :--- | :--- | :--- | :--- |
| **`pm`** | Chief coordinator & advisor | Default entry point ("Propose, Align, Execute"), auto-selects skills or routes attached ones | Strategy proposal, Herdr dispatches, milestone summaries |
| **`intake-analyzer`** | Stage 1 Product Intake | Raw requirement doc, PDF, client brief, unstructured notes, Figma links | `docs/01-intake-overview.html` (interactive dashboard) & `.md` |
| **`gap-analyzer`** | Stage 2 Gap & Edge Case Detection | Missing error states, empty tables, payment failures, permission traps | `docs/02-gap-analysis.html` (story scenarios: "what happens if...") & `.md` |
| **`architecture-advisor`** | Stage 3 System Architecture | Tech stack scoring, database selection, scaling trade-offs, ADRs | `docs/03-architecture-recommendation.html`, Mermaid charts, ADR logs |
| **`user-stories`** | Story Decomposition | Splitting features into atomic, testable single-function user stories | `docs/stories/<role>-jira.csv` and markdown story files |
| **`jira-setup`** | Jira Configuration | Connecting Jira Cloud credentials and testing connection | Verified Jira connection config |
| **`jira-ticket`** | Jira Issue Creation | Pushing user stories to Jira Cloud, linking dependencies | Live Jira ticket keys (e.g. `FCM-101`) |
| **`figma-setup`** | Figma Token Export | Exporting Figma frame PNGs, inspecting node trees & design tokens | `.ai/work/<KEY>/design/*.png` and JSON metadata |
| **`repo-setup`** | Repo Bootstrapping | Cloning, setting up SSH keys, installing dependencies | Initialized workspace environment |
| **`agent-architect`** | Project Agent Scaffolder | Bootstrapping new projects with full 4-tier skills, Herdr templates & failover roles | Complete `.agents/`, `.claude/`, and `SKILL_INVENTORY.md` setup |

---

### Tier 1: Herdr Multi-Agent Orchestration (Root: `.claude/skills/` & `.agents/skills/`)

| Skill | Primary Job | Triggers / When to Use | Output Artifacts |
| :--- | :--- | :--- | :--- |
| **`design-driven-development`** | Core Multi-Agent Workflow | Full-stack feature building with Herdr team (`tech-lead` ➔ `dev` ➔ `reviewer` ➔ `qa`) | `docs/task-plans/<task>/`, `/fcm/log/development/PROGRESS.md`, PR |
| **`jira-work`** | Herdr Ticket Execution | Working a Jira ticket key (`/jira-work FCM-12`) via Herdr background workers | Branch `<KEY>-<short>`, `.ai/work/<KEY>-report.md`, PR, Jira update |
| **`jira-test`** | Regression Suite Runner | Testing merged Jira tickets against Expected Behaviour lines with Playwright | `apps/admin/e2e/regression/<KEY>.spec.ts`, ticket moved to `Done` |
| **`module-codebase-inventory`** | Domain Scanning | Mapping all routes, child components, hooks, APIs, and schemas in a domain | Inventory table of routes, modals, hooks, and schemas |
| **`module-code-review`** | Domain Quality Audit | 5-axis code audit (correctness, rulebook, performance, maintainability, tests) | Prioritized audit plan with file-by-file findings |
| **`review-driven-optimization`** | Multi-Agent Refactoring | Codebase audit + anti-bloat refactoring dispatched via Herdr reviewers | `docs/reviews/<module>-review.md` and refactoring PRs |
| **`check-migrations`** | Migration Verification | Adding or altering backend Drizzle schemas, checking SQL idempotency | Migration verification report & safe migration SQL |
| **`sync-branch`** | Git Hygiene & Rebase | Syncing feature branches with `origin/development` safely | Clean rebased branch ready for PR |
| **`verify-ui`** | Visual Layout Verification | Checking live running frontend against prototype screenshots | UI diff report & comparison screenshots |
| **`plan-first-development`** | Plan-Driven Execution | Breaking complex tasks into discrete phases before touching code | Phased implementation plan |
| **`ticket-driven-development`** | Ticket-Based Execution | Executing structured vertical task tickets | Atomic commits with refs |
| **`daily-standup`** & **`status-update`** | Progress Summaries | Generating daily summaries, work logs, blockers, and milestone updates | Work log entry in `/fcm/log/` |

---

### Tier 2: Specialized Repo Implementation

#### Backend (`backend/.claude/skills/`)

| Skill | Primary Job | Triggers / When to Use | Output Artifacts |
| :--- | :--- | :--- | :--- |
| **`backend-rules`** | Architecture & Traps Guide | Writing or reviewing Drizzle queries, RLS policies, Fastify routes, auth hooks | Rulebook compliance, error-free queries |
| **`new-module`** | 8-Step Backend Pipeline | Adding new Fastify endpoints, database tables, seeds, permissions, tests | Complete backend module (*Table ➔ Migration ➔ Routes ➔ Tests*) |
| **`run-backend`** | Microservices Runner | Starting, curling, and smoke-testing company (:9001), mobile (:9002), admin (:9003) | Live running Fastify services & OTP test sessions |

#### Frontend (`frontend/.claude/skills/`)

| Skill | Primary Job | Triggers / When to Use | Output Artifacts |
| :--- | :--- | :--- | :--- |
| **`ui-components`** | Design System & Styling | Creating or restyling components, modals, dialogs with Tailwind v4 & shadcn | Semantic, accessible UI components matching tokens |
| **`data-and-forms`** | Frontend-to-Backend Wiring | Building list views, forms with Zod + React Hook Form, `useTableQuery` | Bound React screens with mutations, toasts, translations `t()` |
| **`react-best-practices`** | React 19 Performance | Optimizing slow components, eliminating unnecessary re-renders, derived state | Lean, high-performance React 19 components |
| **`next-best-practices`** | Next.js 16 Static Export Rules | Adding routes, handling `output: 'export'`, query params `?id=`, Suspense | Hydration-safe Next 16 static export pages |
| **`run-frontend`** | Portal Runner & Playwright | Launching company (:5600) or admin (:5601) portals and capturing screenshots | Running Next portals & Playwright test screenshots |

---

### Tier 3: Universal Engineering Craftsmanship (`/fcm/agent-skills/skills/`)

*Addy Osmani's 28 production-grade engineering skills:*

| Skill | Primary Purpose | When to Apply |
| :--- | :--- | :--- |
| **`interview-me`** | Intent Extraction | Under-specified asks; asks 1 question at a time with hypothesis & confidence |
| **`spec-driven-development`** | Spec-First Engineering | Writing clear PRD specifications before building code |
| **`test-driven-development`** | Red-Green-Refactor | Writing tests first, minimal passing code, refactoring safely (Beyoncé Rule) |
| **`code-simplification`** | Anti-Bloat Refactoring | Removing cyclomatic complexity, excessive indirection, and dead abstractions |
| **`code-review-and-quality`** | 5-Axis Code Audit | Evaluating correctness, security, performance, maintainability, and test health |
| **`security-and-hardening`** | Threat Modeling & Defense | Auth, RLS isolation, sanitization, secrets handling, OWASP checks |
| **`performance-optimization`** | Bottleneck Elimination | Profiling slow queries, memory leaks, bundle sizes, render waterfalls |
| **`api-and-interface-design`** | Contract Design | REST/Fastify schemas, backwards compatibility, Hyrum's Law |
| **`browser-testing-with-devtools`** | Visual Browser Testing | Live DOM inspection, accessibility, console errors, network latency |
| **`ci-cd-and-automation`** | Pipeline Configuration | GitHub Actions, test automation, branch protection rules |
| **`constraint-driven-development`**| Quality Invariants | Establishing non-negotiable architectural boundaries and invariant checks |
| **`context-engineering`** | Token & Prompt Efficiency | Keeping context windows clean, passing file paths instead of massive dumps |
| **`debugging-and-error-recovery`** | Systematic Root Cause | Diagnosing crashes, silent failures, and tracing stack errors |
| **`deprecation-and-migration`** | Safe Code Retirement | Treating old code as a liability, version deprecation, migration scripts |
| **`documentation-and-adrs`** | Architecture Decisions | Writing durable Architectural Decision Records (ADRs) |
| **`doubt-driven-development`** | Adversarial Stress-Testing | Stress-testing a plan for edge cases before writing implementation code |
| **`frontend-ui-engineering`** | UI Craftsmanship | Accessible, responsive, responsive web components and state flows |
| **`git-workflow-and-versioning`** | Trunk-Based Git Hygiene | Atomic commits, Conventional Commits, clean linear histories |
| **`idea-refine`** | Creative Brainstorming | Exploring multiple structural variations for an early-stage concept |
| **`incremental-implementation`** | Thin Vertical Slices | Shipping working increments under 100 lines at a time |
| **`observability-and-instrumentation`**| Metrics & Logging | Structured JSON logging, tracing, health checks, error alerts |
| **`planning-and-task-breakdown`** | Atomic Task Decomposition | Splitting a major epic into small, verifiable, dependency-ordered tasks |
| **`shipping-and-launch`** | Release Gates | Pre-flight checklists, canary releases, zero-downtime deployment gates |
| **`source-driven-development`** | Codebase Truth Discovery | Reading actual code and database schema before making architectural claims |
| **`using-agent-skills`** | Meta-Guidance | How coding agents discover, load, and chain skills effectively |
