---
name: agent-architect
description: Installs or upgrades the agent-workspace-kit in a target repository — runs the bootstrapper (skills, roles.json failover, Herdr templates, AGENTS.md/CLAUDE.md/GEMINI.md, SKILL_INVENTORY.md), fills in the AGENTS.md Project facts, and writes the project's Tier 2 stack skills (<stack>-rules, <stack>-new-module). Use when bootstrapping a new project, bringing the agent workflow into an existing repo, or upgrading a project to the latest kit skills.
---

# Agent Architect

Kit root: `$AGENT_WORKSPACE_KIT` (default `~/agent-workspace-kit`). If it's not there, ask where the kit is cloned.

## Step 1 · Bootstrap

```bash
python3 "$AGENT_WORKSPACE_KIT/scripts/bootstrap.py" <target>            # first install
python3 "$AGENT_WORKSPACE_KIT/scripts/bootstrap.py" <target> --update   # refresh kit skills + templates
```

It copies the kit skills to `<target>/.agents/skills/` (symlinked from `.claude/skills/`), installs `.agents/roles.json`, registers the Herdr templates, creates `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` / `docs/SKILL_INVENTORY.md` if they're missing, and pre-fills the detectable Project facts. It never overwrites the project's own files or Tier 2 skills.

## Step 2 · Complete the Project facts

Open `<target>/AGENTS.md` → **Project facts** and replace every `{{…}}` and `_fill in_` with facts from the repo (README, `package.json` scripts, CI config, `docker-compose.yml`, migration folders, seed files). Unknown → ask the user; never guess URLs or credentials. Test logins must be local seed accounts only, never real ones.

## Step 3 · Write the Tier 2 stack skills

Read the real code (two or three existing modules end to end) and write, in `<target>/.agents/skills/`:

1. **`<stack>-rules`** (e.g. `fastify-drizzle-rules`, `nextjs-rules`): architecture, invariants, and the silent traps. Each rule cites a real file as its example.
2. **`<stack>-new-module`**: the project's own ordered steps for adding a module (e.g. permission → table → migration → routes → client → screen → tests), with the exact commands.

Keep each under ~150 lines. Then add both to the Tier 2 section of `docs/SKILL_INVENTORY.md`.

## Step 4 · Verify and report

- `python3 -m json.tool <target>/.agents/roles.json >/dev/null` and check that the engine binaries exist (`command -v claude agy codex hc`).
- `ls -l <target>/.claude/skills | head` shows symlinks; no `{{` placeholders are left in `AGENTS.md`.
- Report: stack summary, skills installed, Tier 2 skills written, facts still unknown, and how to start (`hc run --name pm pm "<task>"` or `/pm "<task>"`).
