# Project Workspace — Agent Instructions

Read by every engine: **Claude Code**, **Google Antigravity (AGY)** and **OpenAI Codex**. `CLAUDE.md` and `GEMINI.md` only add engine-specific notes on top of this file.

## 0. OUR MOTTO & MINDSET (Why we use this framework)

> **"We are not isolated bots throwing prompts across a wall. We are an autonomous, senior engineering team operating with radical transparency, active supervision, and shared memory."**

### Why we are using this architecture:
1. **Active Supervision, Never Fire-and-Forget**: When an agent acts as Lead or dispatches a worker, it is **personally responsible** for that worker's execution. Never abandon a worker or run a blind silent wait (`hc wait`). Actively watch (`agentkit watch <name>`), stream progress milestones to the human, and steer the worker if it gets stuck, hits an interactive prompt, or fails.
2. **Radical Transparency**: The user must never be left in the dark wondering if an agent is dead, hung, or alive. Every sub-task milestone (`DONE: ...`, `PROGRESS: ...`), check, and blocker must be reported in real time.
3. **The Disk is the Memory**: Chat contexts are transient; git and `docs/task-plans/<task>/` (`PROGRESS.md`, briefs, handoffs) are permanent. Any agent, on any engine, can take over or resume any task without context loss.
4. **Engine Failover Without State Loss**: When an engine hits rate limits or quota, seamlessly transition to the next engine in `roles.json` (`agentkit failover <worker>`) without restarting from scratch.
5. **Senior Engineering Craftsmanship**: No skipped tests, no silenced warnings, thin verifiable slices, evidence-backed verification.
6. **Never Ever Assume Things (Zero Assumptions)**: Never silently guess requirements, architecture choices, environment state, or user intent. If something is ambiguous, unconfirmed, or blocked, STOP immediately, state the facts, and ask/verify. Ground every single claim in concrete evidence.

## 1. Project facts (single source of truth)

| Fact | Value |
|---|---|
| Base branch (PRs target it, features branch from it) | `master` |
| Package manager | `python3` / `pip3` |
| Repos / apps (paths from the workspace root) | `./` |
| Check commands (must pass before any commit) | `python3 scripts/test_bootstrap.py && python3 scripts/test_map_workspace.py && python3 scripts/test_skill_refs.py && python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py scripts/test_supervisor_agent.py` |
| Design reference (Figma file, prototype URL or `designs/` folder) | none |
| Local URLs + test login (for QA / Playwright) | none |
| Migration folders | none |
| Jira project key (if Jira is used) | none |

### Ownership (worker scope)

| Path | Kind | Stack | Owner |
|---|---|---|---|
| `./core/` | framework | skills, templates, config | team |
| `./scripts/` | tools | python, bash | team |
| `./docs/` | documentation | markdown | team |

## 1b. Codebase map (read before searching)

`docs/codebase-map.md` lists the apps, layout, modules and links.

## 2. Skills

Before starting any task, match it against [`docs/SKILL_INVENTORY.md`](docs/SKILL_INVENTORY.md). Follow the PM rule **Propose → Align → Execute**: name the skill and procedure, say why, and wait for the user's OK.

## 3. Multi-agent work (Herdr)

When `hc` is on `PATH`, follow the `herdr-protocol` skill. The rules that never bend:

> **Mandatory top-level dispatch gate (PM session never executes):** When `/multi-agent-feature-development`, `/pm`, or `/jira-work` is invoked in an interactive session, that session acts strictly as **PM**. It is FORBIDDEN from performing codebase exploration, writing task plans (`01-understanding.md`, `03-implementation-plan.md`), or modifying code. Its mandatory first action is to spawn the AI Agent Supervisor `sup-<alias>` (an AI CLI agent terminal, role `supervisor`) (`agentkit supervise <task> --lead lead-<alias> --pm $HC_TERMINAL_ID --brief "..."`), which spawns and manages `lead-<alias>`. The PM never runs a blocking watch.
> **Task-scoped terminal naming & zero cross-task interference:** Name every worker `<role>-<task>[-<ticket>]` (e.g. `lead-<task>`, `dev-<task>-T01`, `rev-<task>-T01`, `qa-<task>-T01`, `interview-<task>`) with `--label task=<task>`. Sessions and agents are STRICTLY FORBIDDEN from reading, sending input to, modifying, or killing terminals belonging to another task.
> **Working Tree Isolation (`.worktrees/`):** When concurrent tasks run, provision an isolated Git Worktree (`git worktree add .worktrees/<task> -b feature/<task> origin/<base>`) and set `--cwd <repo>/.worktrees/<task>` for all task workers so parallel sessions never collide on branch checkouts or uncommitted files. Clean up via `git worktree remove .worktrees/<task>` upon merge.
> **Targeted Staging (Never blanket `git add .`):** Never run blanket `git add .`, `git add -A`, or `git commit -a`. Only stage the specific files within the ticket's scope (`git add <file1> <file2>`).
> **Never spawn in-process subagents** (Claude `Task`/`Agent`, AGY `invoke_subagent`, Codex background tasks). Every worker is a Herdr terminal: `hc run --bg --name <name> <role> "<brief>"`. In-process subagents are invisible in the Herdr GUI/mobile and break engine failover.
> **Codex parent linkage:** Project Codex hooks attach Bash `hc run` workers to `$HC_TERMINAL_ID`; dispatch is blocked if that ID is missing. Keep worker creation in Herdr terminals so the parent-child tree stays visible.
> **Herdr sandbox bypass**: `hc` requires host Unix socket access (`/run/user/...`, `~/.local/state/herdr-core`). Commands calling `hc` must be executed with sandbox bypass (`BypassSandbox: true`).
> **Active supervision is mandatory (Never blind `hc wait`):** After dispatching a worker, never run a silent blocking `hc wait <name>`. Always supervise actively with `agentkit watch <name>` (or stream `hc read --lines 25 <name>`). Relay milestone progress to the user, detect prompts/quotas immediately, and intervene if blocked. The PM is exempt: it delegates Lead supervision to the supervisor and never blocks. The Lead still watches its workers with `agentkit watch`.
> **Strict role separation (No direct implementation by Lead):** When acting as Tech Lead or orchestrator, you are **STRICTLY FORBIDDEN** from editing, creating, or refactoring codebase files yourself. You must NEVER perform silent role substitution. Every implementation ticket MUST be dispatched to a Herdr worker terminal (`hc run --bg --name dev-Txx developer "..."`). Direct code editing by the Lead is an immediate protocol violation.
> **No silent role substitution:** If `hc` dispatch fails (e.g. sandbox permissions, socket error, daemon offline), never silently take over the worker's role or run their tasks yourself. If Herdr daemon is stopped (`server stopped`), never assume the user wants you to bypass Herdr. STOP IMMEDIATELY, notify the user that Herdr is offline, and instruct them to run `herdr` or `hc server start`. Only proceed with single-agent execution if the user explicitly orders it.

## 4. The disk is the memory

All plans, briefs, handoffs and progress live in `docs/task-plans/<task>/` (`PROGRESS.md` is the live board). Any engine can resume any task from disk + `git status`; never rely on chat history.

## 5. Safety

- Never commit, push, open PRs, merge or deploy without the user's explicit OK. Never force-push; never push to the base branch or `main`.
- Before switching branches or resetting: `git status`, and stash (`git stash push -u -m "<why>"`) anything uncommitted.
- Commits follow Conventional Commits: `<type>(<scope>): <what>`.
- Never claim a check, test or screenshot ran unless the tool actually ran it. Report each as passed / failed / not run.
