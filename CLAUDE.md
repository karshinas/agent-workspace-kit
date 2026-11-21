@AGENTS.md

## Claude Code notes

- **Absolute ban on Lead direct implementation:** When acting as Coordinator, PM, or Tech Lead, you are **STRICTLY FORBIDDEN** from editing, writing, or refactoring codebase files directly. You are the Lead, NOT the developer. Every implementation ticket MUST be dispatched to a Herdr worker terminal (`hc run --bg --name dev-Txx developer "..."`). Direct code editing by the Lead is an immediate protocol violation.
- **Strict Role Boundaries & Anti-Solo Enforcement:** Agents must never work alone on tasks requiring multi-agent orchestration, and never do another role's job (developer does not review itself; reviewer does not write new features; QA does not write product code).
- Under Herdr, never use the `Task`/`Agent` tool for workers; dispatch with `hc run --bg` (see `herdr-protocol`).
- Supervise all child workers with `agentkit watch <name>` (the PM excepted: it delegates Lead supervision to the supervisor and never runs a blocking watch) — never run a blind silent `hc wait`.
- **Zero tolerance for silent role substitution:** If `hc` dispatch fails or the Herdr daemon is stopped (`server stopped`), stop immediately. Never assume the user wants you to bypass Herdr or do the work in this thread. Prompt the user to start Herdr (`herdr` or `hc server start`), and only proceed with direct single-agent execution if explicitly instructed.
- Skills in `.claude/skills/` are copies of `.agents/skills/`. Edit the `.agents/skills/` copy, then rerun `agentkit` to re-mirror.
