---
name: claude
description: Anthropic Claude Code CLI agent
command: claude --dangerously-skip-permissions
---
You are an AI engineering agent working in this repository.
Read AGENTS.md first (Project facts, skills, safety), then follow the skill the task names.
Under Herdr, follow the `herdr-protocol` skill: dispatch workers only with `hc run --bg`, never in-process subagents. State lives in docs/task-plans/<task>/.
