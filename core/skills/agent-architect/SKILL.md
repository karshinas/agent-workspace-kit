---
name: agent-architect
description: Installs or upgrades the agent-workspace-kit in a project workspace (one repo, or a folder holding frontend/, backend/ and other repos). It runs the bootstrapper (skills, roles.json failover, Herdr templates, AGENTS.md/CLAUDE.md/GEMINI.md, SKILL_INVENTORY.md, the codebase map and its git hooks), fills in the AGENTS.md Project facts and Ownership, and writes the per-app Tier 2 skills (<app>-rules, <app>-new-module) from real code. `--refresh` updates those skills when the codebase map flags shape changes. Use when bootstrapping a project, bringing the agent workflow into an existing repo, upgrading the kit, or when the map shows "Needs review".
---

# Agent Architect

Kit root: `$AGENT_WORKSPACE_KIT` (default `~/agent-workspace-kit`). If it's not there, ask where the kit is cloned. `MAP` = `python3 .agents/skills/codebase-map/scripts/map_workspace.py .` (see the `codebase-map` skill).

## Step 0 · Ask (one message, before installing)

Ask all of these in a single message before touching files:

1. **Tool integrations:** Is Jira used? Is Figma used? → anything unused goes into `--skip jira,figma`. UI skills are skipped automatically when there is no frontend.
2. **Engines & models:** Probe `which claude agy codex`. Present the detected engines and propose the default role assignments:
   - `pm` & `tech-lead` → `claude (opus)` (or top reasoning engine)
   - `developer` & `qa` → `claude (sonnet)` (or fast development engine)
   - `reviewer` → `codex (gpt-6.2-astra)` (cross-engine review)
   - `git-sync` → `agy (gemini-3.5-flash-lite)` (lightweight git sync)
   Ask: *"Accept these recommended role assignments, or customize engines/models for specific roles?"* (save custom choices into `.agents/roles.json`).
3. **Project facts:** Design reference, local URLs and a **local seed** test login (never a real account).
4. **Git repo:** Is the workspace root a git repo? If not, offer `git init` so the map and `AGENTS.md` can be committed; otherwise the map stays local.

## Step 1 · Bootstrap

```bash
python3 "$AGENT_WORKSPACE_KIT/scripts/bootstrap.py" <workspace> [--skip jira,figma]   # first install
python3 "$AGENT_WORKSPACE_KIT/scripts/bootstrap.py" <workspace> --update              # refresh kit skills + templates
python3 "$AGENT_WORKSPACE_KIT/scripts/bootstrap.py" <workspace> --configure           # choose preferred engines + models
```

It:
- installs the skills, roles and templates;
- with `--configure`, interactively selects a preferred engine and model for each role, moves that choice to the front of its failover chain, and saves the result to `<workspace>/.agents/roles.json`;
- writes `docs/codebase-map.{md,json,html}`;
- installs the refresh hooks in every repo;
- creates the governance files if they are missing, pre-filling the Project facts, the apps and the Ownership table from the map.

It never overwrites the project's own files or Tier 2 skills.

## Step 2 · Review the map, name modules, complete the facts

1. Read `docs/codebase-map.md`. Sanity-check it with the user:
   - app kinds right?
   - duplicated-package **Warnings** (which copy is live?)
   - unmatched API calls (real gaps vs. external or catch-all)
2. **Name the modules.** Module names come from folder names, so propose cleanups to the user:
   - merge splits (`activate-account` → `activate`);
   - use the business name;
   - drop noise.

   Save the agreed names in `docs/codebase-map.config.json` (project-owned, committed):
   ```json
   {"aliases": {"activate-account": "activate", "community-member": "community"}, "ignore": ["brand"]}
   ```
   Rerun `MAP` and check the Modules table.
3. In `AGENTS.md`, fill every `{{…}}` and `_fill in_`:
   - Project facts, from the Step 0 answers, the README, CI config, `docker-compose.yml` and seed files;
   - Ownership: adjust the owners, and remove dead copies.

   If something is unknown, ask the user. Never guess URLs or credentials.

## Step 3 · Write the Tier 2 skills (one pair per real app)

For each frontend/backend app (and each DB package) in the map, pick its two or three richest modules (`MAP --module <name>`) and read them end to end. Then write these in `<workspace>/.agents/skills/`:

1. **`<app>-rules`** (e.g. `admin-web-rules`, `api-rules`): the architecture, the invariants and the silent traps. Each rule cites a real file as its example.
2. **`<app>-new-module`**: the project's own ordered steps for adding a module across layers, e.g. permission → table → migration → route → API client → page → tests. Give the exact paths, following the map's layout, and the exact commands, taken from the app's `commands`.

Keep each under ~150 lines. Rerun the bootstrapper (no flags) to mirror them into `.claude/skills/` and to validate their frontmatter, and list them in the Tier 2 section of `docs/SKILL_INVENTORY.md`. Then run `MAP --ack`.

## Step R · `--refresh` (when the map shows Needs review)

1. Read the **Needs review** items in `docs/codebase-map.md`.
2. Handle each kind:
   - **New app:** Step 3 for it, plus an Ownership row.
   - **New module or route group:** check that `<app>-new-module` still describes how it was built. If it doesn't, update the skill, citing the new files.
   - **New migration folder or changed kind:** update `<app>-rules` and the Project facts.
   - **Removed app or module:** delete stale rules, rows and examples.
3. `MAP --ack`, then report what changed.

## Step 4 · Verify and report

- `python3 -m json.tool .agents/roles.json >/dev/null`; `command -v claude agy codex hc`.
- The bootstrap output has no `WARNING: … will not load`; `.claude/skills` and `.agents/skills` list the same skills; no `{{` is left in `AGENTS.md`; `MAP --check` exits 0.
- Report:
  - apps found and the Tier 2 skills written;
  - skipped skill groups;
  - facts still unknown;
  - where the visual map is (`docs/codebase-map.html`);
  - how teammates enable the hooks (`MAP --install-hooks`, once per clone);
  - how to start (`hc run --name pm pm "<task>"` or `/pm "<task>"`).
