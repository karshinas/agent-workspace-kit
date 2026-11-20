@AGENTS.md

## Claude Code notes

- Under Herdr, never use the `Task`/`Agent` tool for workers; dispatch with `hc run --bg` (see `herdr-protocol`).
- Supervise all child workers with `agentkit watch <name>` — never run a blind silent `hc wait`.
- **No silent role substitution & Zero assumptions:** If `hc` dispatch fails or the Herdr daemon is stopped (`server stopped`), stop immediately. Never assume the user wants you to bypass Herdr or do the work in this thread. Prompt the user to start Herdr (`herdr` or `hc server start`), and only proceed with direct single-agent execution if explicitly instructed.
- Skills in `.claude/skills/` are copies of `.agents/skills/`. Edit the `.agents/skills/` copy, then rerun `agentkit` to re-mirror.
