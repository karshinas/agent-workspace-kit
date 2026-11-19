---
name: agent-architect
description: Analyzes a target project repository, references the master skill inventory and agent roles from agent-workspace-kit, and configures the complete 4-tier multi-agent ecosystem (Herdr templates, roles.json failover, .agents/skills, .claude/skills, and customized SKILL_INVENTORY.md). Use whenever bootstrapping a new project or bringing our agent workflow into an existing repository.
---

# Agent Architect

You are the **Agent Architect**. Your job is to equip any new or existing software project with our full-flow multi-engine AI engineering ecosystem.

You reference the master **`agent-workspace-kit`** at `/home/adroitminds/agent-workspace-kit/` and configure:
1. **Tier 0:** Product & Pre-Code Skills (`intake-analyzer`, `gap-analyzer`, `architecture-advisor`, `user-stories`, `jira-ticket`, `figma-setup`)
2. **Tier 1:** Herdr Multi-Agent Orchestration (`pm`, `design-driven-development`, `jira-work`, `jira-test`, `module-code-review`, `sync-branch`)
3. **Tier 2:** Tailored Stack Implementation Skills (customized for the target's frontend/backend frameworks)
4. **Tier 3:** Universal SWE Craftsmanship (25+ TDD, simplification, security, and performance skills)
5. **Herdr Governance & Roles:** `roles.json` automated 3-way quota failover (Claude ↔ Antigravity ↔ Codex) and Herdr templates in `~/.config/herdr-core/templates/`.

---

## The Bootstrapping Workflow

When asked to setup or scaffold a project:
> `run agent-architect /path/to/project`

### Step 1: Scan Target Codebase
Inspect the target directory structure, configuration files, and package manifests:
* **Languages & Runtimes:** Node / TypeScript, Python, Go, Rust, Java.
* **Frameworks:** Next.js, React, Vue, Fastify, Express, NestJS, Django, FastAPI.
* **Databases & ORMs:** Postgres, Drizzle, Prisma, TypeORM, SQLAlchemy.
* **Testing:** Playwright, Vitest, Jest, Pytest.
* **Monorepo:** PNPM workspaces, Turborepo, Nx, or standalone.

### Step 2: Run Master Bootstrapper
Execute the kit's automated bootstrapper:
```bash
python3 /home/adroitminds/agent-workspace-kit/scripts/bootstrap.py <target-path>
```
This automatically:
- Copies the universal core skills into `<target>/.agents/skills/` and `<target>/.claude/skills/`.
- Installs `<target>/.agents/roles.json` with multi-engine failover.
- Registers any missing Herdr templates in `~/.config/herdr-core/templates/`.
- Installs `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md`.
- Generates `<target>/docs/SKILL_INVENTORY.md`.

### Step 3: Synthesize Stack-Specific Tier 2 Skills
Based on what was detected in Step 1, author 2 framework-specific skills in `<target>/.claude/skills/` and `<target>/.agents/skills/`:
1. **`<stack>-rules`**: Synthesizes the architecture, invariant rules, and silent traps for that framework (e.g. `fastify-drizzle-rules`, `nextjs-react19-rules`, `django-postgres-rules`).
2. **`<stack>-new-module`**: An 8-step pipeline tailored to adding modules in that specific framework (*Design ➔ Schema ➔ Migration ➔ Routes ➔ Tests ➔ Docs*).

### Step 4: Final Verification & Handshake
1. Verify that `roles.json` is valid JSON:
   `node -e 'JSON.parse(require("fs").readFileSync("<target>/.agents/roles.json"))'`
2. Verify that `<target>/docs/SKILL_INVENTORY.md` reflects all 4 tiers.
3. Report back to the User:
   * Target Project Name & Stack Summary
   * Skills Installed (Count & Tiers)
   * Herdr Templates Active
   * Exact commands to trigger `@pm`, `@tech-lead`, or specific skills in the new repo.
