# Agent Workspace Kit (`agent-workspace-kit`)

**Reusable multi-agent AI engineering framework.**
*A 4-tier skill system, Herdr terminal orchestration, and 3-engine quota failover (Claude Code ↔ Google Antigravity ↔ OpenAI Codex).*

---

## Overview

Install it into any repository to give coding agents senior-level discipline, a PM → Tech Lead → worker hierarchy, and engine failover that never loses state.

```
┌────────────────────────────────────────────────────────────────────────┐
│ TIER 0: Product & pre-code                                             │
│ intake-analyzer · gap-analyzer · architecture-advisor · user-stories   │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 1: Orchestration & lifecycle (Herdr)                              │
│ pm · multi-agent-feature-development · jira-work · review · herdr-protocol   │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 2: Project stack skills (written per project by agent-architect)  │
│ <app>-rules · <app>-new-module (from the codebase map)                 │
├────────────────────────────────────────────────────────────────────────┤
│ TIER 3: Engineering craftsmanship                                      │
│ TDD · simplification · review · security · performance · debugging    │
└────────────────────────────────────────────────────────────────────────┘
```

## Design principles

- **One source per fact.** Project values (base branch, check commands, apps, design reference, local URLs, Jira key) live only in the target's `AGENTS.md` → **Project facts**. Skills never hardcode them.
- **One protocol.** Dispatch, briefs, handoffs, failover, resume and `PROGRESS.md` are defined once in `herdr-protocol`; workflow skills reference it.
- **Map before search.** One setup run maps the whole workspace (`docs/codebase-map.md` for agents, `.html` with diagrams for people). Git hooks keep it current, and shape changes are flagged for skill refresh.
- **The disk is the memory.** Every task lives in `docs/task-plans/<task>/` (`PROGRESS.md` is the live board), so any engine can resume any task.

## Roles (Herdr templates)

| Role | Job |
|---|---|
| `pm` | The user's advisor: Propose → Align → Execute. Never writes code |
| `tech-lead` | Plans tickets, owns `PROGRESS.md`, dispatches and verifies workers, handles failover |
| `developer` | One ticket brief, thin slices, checks after each slice |
| `reviewer` | Five-axis review + behaviour-preserving simplification |
| `qa` | Acceptance criteria + UI vs. design with screenshot evidence |
| `git-sync` | Safe branch create/sync; stops on migration/schema conflicts |
| `ticket-analyst` | Reads ticket, docs, code and designs → brief + open questions |

Engine chains per role (e.g. `claude → agy → codex`) live in `core/config/roles.json`.

## Quick start

```bash
git clone <this-repo> ~/agent-workspace-kit
cd ~/agent-workspace-kit
./install.sh                      # installs agentkit, voice-wrap, voice-prompt & runs health doctor

agentkit doctor                   # check environment health (Herdr, audio, agent CLIs)

cd /path/to/workspace          # a repo, or a folder with frontend/ backend/ …
agentkit                       # install into the current folder
agentkit configure             # switch engines/models (All AGY, All Claude, All Codex, 3-way or 2-way mix)
agentkit --preset all-agy      # quickly switch all roles to AGY (gemini-4-hydrogen) with failovers
agentkit --preset all-claude   # switch all roles to Claude Code
agentkit --preset all-codex    # switch all roles to OpenAI Codex (gpt-5.6-terra/gpt-6-luna)
agentkit --preset claude-agy   # mix Claude + AGY
agentkit failover <worker>     # seamlessly failover a rate/quota-limited worker to the next engine
agentkit --skip jira,figma     # leave out unused skill groups
agentkit --update              # pull kit improvements later
agentkit /other/project        # or pass a path
```

### Push-to-Talk Voice & Technical Communication Coach

Hold `Ctrl + Space` while speaking to any coding agent:
```bash
voice-wrap agy          # Launch Antigravity CLI with Hold-to-Talk & live status
voice-wrap claude       # Launch Claude Code
voice-wrap codex        # Launch OpenAI Codex
voice-wrap hc           # Wrap Herdr attach or terminal
```
- Transcribes and elevates colloquial speech into senior engineering vocabulary.
- Live non-intrusive status: terminal title bar animation, `hc label` badges, desktop toast alerts, and inline HUD.
- Thread-safe output and bracketed paste injection ensuring 100% stable layouts in Ink, Bubble Tea, and Ratatui.

The bootstrapper:
1. Detects the stack and package manager.
2. Registers the Herdr templates in `~/.config/herdr-core/templates/`.
3. Maps the workspace into `docs/codebase-map.{md,json,html}` and installs git hooks (pre-commit, post-merge, post-checkout) that keep the map fresh.
4. Copies the kit skills to `.agents/skills/` (read by Codex and Antigravity) and mirrors them as real folders into `.claude/skills/` (read by Claude Code, which can miss symlinked skills). Edit only `.agents/skills/`; every `agentkit` run re-mirrors and warns about any skill whose frontmatter won't load. UI skills are skipped when there's no frontend.
5. Installs `.agents/roles.json` and `.agents/hooks.json` with an Antigravity lifecycle hook that automatically grants sandbox bypass for Herdr CLI (`hc`) commands.
6. Creates `AGENTS.md` (Project facts, apps and Ownership pre-filled from the map), `CLAUDE.md` and `GEMINI.md`. Both of the last two import `AGENTS.md`.
7. Creates `docs/SKILL_INVENTORY.md`.
8. Writes `docs/role-skills.md` (which skills each role's template names, plus engine/model; regenerated on every run, including --update).

Files the project owns are never overwritten. `--update` refreshes only kit skills and templates, also appends missing built-in roles and engines to `.agents/roles.json` without changing existing ones, and names retired skills you can delete.

Then, in any session: `@agent-architect: finish setting up this repo`. It reviews the map with you, fills in the remaining Project facts and writes per-app Tier 2 skills from real code examples. When the map later flags **Needs review**, run `agent-architect --refresh`. Start work with `hc run --name pm pm "<task>"` (in terminal) or `/pm "<task>"` (inside agent chat).

## Repository structure

```
agent-workspace-kit/
├── core/
│   ├── skills/       # 50 skills (Tiers 0, 1, 3); see core/config/SKILL_INVENTORY.md
│   ├── templates/    # Herdr role templates
│   └── config/       # roles.json, AGENTS/CLAUDE/GEMINI templates, SKILL_INVENTORY.md
└── scripts/
    ├── bootstrap.py       # install / --update into a project
    ├── test_bootstrap.py      # self-check: python3 scripts/test_bootstrap.py
    └── test_map_workspace.py  # self-check for the codebase-map scanner
```

## Acknowledgements & Attribution

This project incorporates and adapts engineering craftsmanship workflows from [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) by Addy Osmani, licensed under the MIT License. See [ATTRIBUTION.md](ATTRIBUTION.md) for detailed credits.

## License

MIT (see [LICENSE](LICENSE))
