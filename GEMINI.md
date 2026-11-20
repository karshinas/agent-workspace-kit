@AGENTS.md

## Antigravity (AGY) notes

- **Never call `invoke_subagent`.** Dispatch every worker with `run_command` → `hc run --bg --name <name> <role> "<brief>"` (see the `herdr-protocol` skill).
- **Active supervision is mandatory:** Supervise child workers with `agentkit watch <name>` — never run a blind silent `hc wait`.
- **Herdr (`hc`) unsandboxed execution (mandatory):** `hc` controls host terminal processes and connects over Unix domain sockets (`/run/user/...`, `~/.local/state/herdr-core`). Standard sandboxed execution fails with read-only filesystem errors. **Always execute `hc` commands with `BypassSandbox: true` directly.** Do not attempt sandboxed first.
- **Git writes:** Modifying `.git` requires host filesystem write access. Always run git write commands (`git checkout -b`, `git commit`, `git merge`, `git push`) with `BypassSandbox: true`.
- **No silent role substitution & Zero assumptions:** If `hc` dispatch fails or the Herdr daemon is stopped (`server stopped`), stop and report to the user immediately. Never assume the user wants you to bypass Herdr or silently execute worker roles yourself. Prompt the user to start the Herdr daemon (`herdr` or `hc server start`), and only proceed with direct execution if explicitly instructed.
- Read `AGENTS.md` first on every task: project facts, motto & mindset, skill lookup and safety rules live there.
