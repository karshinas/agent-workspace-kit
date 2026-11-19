# Agent Workspace Kit (`agent-workspace-kit`)

**Enterprise-Grade Multi-Agent AI Engineering Framework**  
*Universal 4-tier skill system, Herdr terminal orchestration, and 3-engine automatic quota failover (Claude Code ↔ Google Antigravity ↔ OpenAI Codex).*

---

## Overview

`agent-workspace-kit` packages the complete end-to-end AI engineering methodology into a standalone, reusable repository. When installed into any software project, it gives coding agents senior-level discipline, hierarchical multi-agent coordination, and automated engine failover.

```
┌────────────────────────────────────────────────────────────────────────┐
│ TIER 0: Pre-Code & Product Strategy (Root Workspace)                   │
│ Transform raw PRDs, briefs, and Figma frames into verified specs       │
│ intake-analyzer · gap-analyzer · architecture-advisor · user-stories   │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 1: Herdr Multi-Agent Orchestration (Root Workspace)               │
│ Autonomous multi-terminal development with strict role boundaries      │
│ pm · tech-lead · developer · reviewer · qa · git-sync                  │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 2: Specialized Stack Implementation (Frontend & Backend)          │
│ Framework rules, Drizzle/Prisma schemas, Next.js/React 19 patterns     │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 3: Universal Engineering Craftsmanship (25+ SWE Skills)           │
│ Strict TDD, Beyoncé Rule, Chesterton's Fence, 5-axis quality audits    │
└────────────────────────────────────────────────────────────────────────┘
```

---

## Core Capabilities

### 1. Hierarchical Multi-Agent Orchestration (Herdr)
Instead of chaotic, unmonitored in-process sub-threads, workers operate as independent, monitorable terminal cards via **Herdr (`hc`)**:
* **`@pm` (Project Manager)**: Acts as the user's strategic advisor. Follows the **"Propose, Align, Execute"** protocol, auto-selects skills, clarifies scope via `interview-me`, and oversees progress.
* **`@tech-lead` (Technical Lead)**: Plans architecture, breaks down epics into thin vertical slices (<100 lines), and dispatches background workers.
* **`@developer` (Developer)**: Implements single ticket briefs with immediate typecheck and unit test verification.
* **`@reviewer` (Reviewer & Simplifier)**: Enforces 5-axis audits (correctness, rulebook, performance, maintainability, tests) and eliminates over-engineering.
* **`@qa` (QA Verifier)**: Verifies user-visible behavior against Figma/prototypes with screenshot evidence.
* **`@git-sync` (Git Specialist)**: Enforces safe trunk-based rebase workflows with zero merge conflicts.

### 2. 3-Engine Automated Quota Failover (`roles.json`)
If Anthropic Claude Code hits rate limits or token exhaustion, Herdr seamlessly fails over to Google Antigravity (AGY) or OpenAI Codex without dropping state or losing context:
```
Claude Code (Opus/Sonnet) ──[quota limit]──▶ Google Antigravity (Gemini) ──[quota limit]──▶ OpenAI Codex
```
All progress, plans, and briefs are stored on disk (`docs/task-plans/` and `log/development/PROGRESS.md`), allowing any engine to resume instantly.

---

## Quick Start: Bootstrapping a New Project

You can bootstrap any new or existing repository in two ways:

### Method A: One-Command CLI Bootstrapper
Run the python bootstrapper and pass the path to your target project:

```bash
python3 /home/adroitminds/agent-workspace-kit/scripts/bootstrap.py /path/to/my-new-project
```

The bootstrapper will:
1. Detect your project's languages, frameworks, databases, and test tools.
2. Install `.agents/skills/` and `.claude/skills/` (Tiers 0, 1, and 3).
3. Configure `.agents/roles.json` with the 3-engine failover matrix.
4. Register the complete Herdr agent template suite in `~/.config/herdr-core/templates/`.
5. Generate the tailored governance instructions (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`).
6. Create `docs/SKILL_INVENTORY.md` customized to your project.

---

### Method B: Via Agent Architect Skill (`@agent-architect`)
Inside any AI coding session (Claude Code, Antigravity, or Herdr terminal):

```text
@agent-architect: scaffold the new project at /path/to/my-new-project
```

The agent will inspect the target project, run the bootstrapper, synthesize framework-specific Tier 2 implementation skills (`<stack>-rules`, `<stack>-new-module`), and verify the environment.

---

## Repository Structure

```
agent-workspace-kit/
├── core/
│   ├── skills/              # 49 core skills across Tiers 0, 1, and 3
│   │   ├── pm/
│   │   ├── intake-analyzer/
│   │   ├── gap-analyzer/
│   │   ├── architecture-advisor/
│   │   ├── design-driven-development/
│   │   ├── test-driven-development/
│   │   └── ...
│   ├── templates/           # Herdr agent templates (~/.config/herdr-core/templates)
│   │   ├── pm.md
│   │   ├── tech-lead.md
│   │   ├── developer.md
│   │   ├── reviewer.md
│   │   ├── qa.md
│   │   └── ...
│   └── config/              # Template governance files and failover matrix
│       ├── roles.json
│       ├── AGENTS.md.template
│       ├── CLAUDE.md.template
│       ├── GEMINI.md.template
│       └── SKILL_INVENTORY.md
├── scripts/
│   └── bootstrap.py         # Automated multi-project scaffolding script
└── README.md
```

---

## License

MIT — Feel free to use, customize, and deploy across all your commercial and personal projects.
