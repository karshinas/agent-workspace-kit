# Skill Inventory

> **Agents:** match every task here before starting. Pick the **lightest** skill that fully does the job. Project values (base branch, check commands, URLs, Jira key) live in `AGENTS.md` → Project facts, never in skills.

## Quick routing

| The ask | Skill |
|---|---|
| Vague ask, unclear intent | `interview-me` (then route again) |
| Raw idea, needs shaping | `idea-refine` |
| New project docs / PRD / Figma / HTML to understand | `intake-analyzer` → `gap-analyzer` → `architecture-advisor` |
| Write user stories / push them to Jira | `user-stories` → `jira-ticket` |
| Small fix or feature, one agent, one session | `implement` |
| Feature across layers or sessions, with a team | `design-driven-development` |
| Work on a Jira ticket | `jira-work` (then `jira-test` after merge) |
| Review my branch before a PR | `review` |
| Review a module, report only (one agent) | `module-code-review` |
| Audit / clean up / optimize a whole module | `review-driven-optimization` |
| Where is X / what files make up a module | `codebase-map` (`--module <name>`) |
| Map every file of a module, imports traced | `module-codebase-inventory` |
| Check a running screen against the design | `verify-ui` |
| Create or sync a branch | `sync-branch` (+ `check-migrations` if migrations changed) |
| Daily standup | `daily-standup` |
| Branch summary / status update | `status-update` |
| Set up a repo, Jira, Figma or this kit | `repo-setup`, `jira-setup`, `figma-setup`, `agent-architect` |
| Something is broken | `debugging-and-error-recovery` |

## Tier 0 · Product & pre-code

| Skill | Job | Output |
|---|---|---|
| `pm` | Entry point: propose skill + procedure, wait for approval, run it or dispatch the Tech Lead | Proposal, milestone reports |
| `intake-analyzer` | Stage 1: understand raw input (PDF, DOCX, Figma, HTML) | `docs/01-project-overview.html`, `01-requirements-understanding.md`, `project-context.md` |
| `gap-analyzer` | Stage 2: missing flows, states, edge cases, as "what happens if…" scenarios | `docs/02-gap-analysis.html` + `.md` |
| `architecture-advisor` | Stage 3: score candidate stacks against drivers, pick one, write ADRs | `docs/04-architecture.html` + `.md` |
| `user-stories` | One-function stories in the house format | `docs/stories/<role>-jira.csv` + `.md` |
| `jira-ticket` | Create Jira tickets from stories or plain words | Jira keys |
| `jira-setup` · `figma-setup` · `repo-setup` | Guided connection/setup (tokens never in chat) | Working CLI / clone |
| `agent-architect` | Install or `--update` this kit, fill Project facts + Ownership, write per-app Tier 2 skills, `--refresh` on map changes | `.agents/`, `AGENTS.md`, Tier 2 skills |

## Tier 1 · Orchestration & lifecycle

| Skill | Job | Output |
|---|---|---|
| `herdr-protocol` | **Shared rules** for every multi-agent skill: dispatch, briefs, handoffs, failover, resume, `PROGRESS.md` | — |
| `design-driven-development` | Team feature workflow: plan as tickets → approval → build/review/QA per ticket → convergence → PR | `docs/task-plans/<task>/` |
| `jira-work` | Jira ticket end to end, with Jira status kept in step | Branch, local commits, report → PR + comment |
| `jira-test` | Regression tests per Expected Behaviour line; Done or Bug tickets | `e2e/regression/<KEY>-*.spec.ts` |
| `implement` | Single-agent change: rules → design → inspect → plan → build → checks → log | Diff + run-log entry |
| `review` | Branch diff vs. the base branch → merge verdict | Findings + verdict |
| `review-driven-optimization` | Module audit (4 pillars) → approval → behaviour-preserving refactor | `docs/reviews/<module>/` |
| `codebase-map` | Workspace map: apps, modules, UI → API → DB links; hooks keep it fresh | `docs/codebase-map.{md,json,html}` |
| `module-codebase-inventory` | Every file of a module, by name + import tracing | `00-inventory.md` |
| `verify-ui` | Design match, journeys, real vs. mock data, network → QA report | `qa-<ticket>.md` + screenshots |
| `module-code-review` | Report-only module review by one agent (four pillars), no code changes | `docs/reviews/<module>/module-review.md` |
| `daily-standup` | Today's standup from git, after yesterday's update | `log/standup-<date>.md` |
| `sync-branch` · `check-migrations` | Safe branch create/sync; migration numbering vs. base | Clean branch / verdict |
| `status-update` | Standup or branch summary from git | Slack-ready update |

## Tier 2 · Project stack skills

Written per project by `agent-architect` from the real code; they live only in the project. Typical, per app: `<app>-rules` (invariants and traps) and `<app>-new-module` (ordered steps for adding a module). List them here:

| Skill | Job |
|---|---|
| _add yours_ | |

## Tier 3 · Engineering craftsmanship

> **Attribution:** Skills in Tier 3 are adapted from [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (Addy Osmani, MIT License). See [ATTRIBUTION.md](../../ATTRIBUTION.md) for full credits.

| Skill | Use when |
|---|---|
| `using-agent-skills` | Starting a session: core operating behaviours and how skills chain |
| `spec-driven-development` | No spec exists yet for a new project or feature |
| `planning-and-task-breakdown` | Turning a spec into ordered, sized tasks |
| `incremental-implementation` | Building in thin, verifiable slices |
| `test-driven-development` | Any logic, bug fix or behaviour change (red → green → refactor) |
| `code-review-and-quality` | The five-axis review used by `review` and reviewers |
| `code-simplification` | Making working code clearer without changing behaviour |
| `debugging-and-error-recovery` | Failing tests, broken builds, unexpected behaviour |
| `doubt-driven-development` | Cross-examining a non-trivial decision with a fresh-context reviewer |
| `constraint-driven-development` | Writing the project's quality bar down as a contract |
| `context-engineering` | Setting up or repairing agent context and rules files |
| `source-driven-development` | Checking an approach against official docs before building |
| `api-and-interface-design` | Designing APIs, module boundaries, public interfaces |
| `frontend-ui-engineering` | Accessible, responsive production UI |
| `accessibility-engineering` | WCAG 2.2 AA audit of an existing interface and fixing the violations |
| `browser-testing-with-devtools` | Inspecting DOM, console, network and performance in a real browser |
| `security-and-hardening` | Input handling, auth, secrets, OWASP checks |
| `performance-optimization` | Measured performance work on frontend, backend or DB |
| `observability-and-instrumentation` | Logging, metrics, tracing, alerts |
| `git-workflow-and-versioning` | Commits, branching, conflicts, worktrees |
| `ci-cd-and-automation` | Pipelines and quality gates |
| `deprecation-and-migration` | Retiring systems and migrating users |
| `documentation-and-adrs` | ADRs and lasting docs |
| `shipping-and-launch` | Pre-launch checklists, staged rollout, rollback |
| `interview-me` · `idea-refine` | Pin down intent · shape a raw idea |
