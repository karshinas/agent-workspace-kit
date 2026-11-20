@AGENTS.md

## Claude Code notes

- Under Herdr, never use the `Task`/`Agent` tool for workers; dispatch with `hc run --bg` (see `herdr-protocol`).
- Supervise all child workers with `agentkit watch <name>` — never run a blind silent `hc wait`.
- Skills in `.claude/skills/` are copies of `.agents/skills/`. Edit the `.agents/skills/` copy, then rerun `agentkit` to re-mirror.
