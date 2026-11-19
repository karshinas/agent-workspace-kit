---
name: status-update
description: Writes a human-readable progress update from git history — either a daily standup (the user pastes yesterday's update; only work after it counts, same format) or a branch hand-off summary. Facts only from git log and the task PROGRESS.md run logs. Use for "daily status", "standup", "status update", "what did I do today", "summarise this branch".
---

# Status update

## 1. Scope

- **User pasted a previous update** → its date is the cutoff: include only commits after that day (`--after="<YYYY-MM-DD> 23:59"`). No date in it → ask which date it covers.
- **No previous update** → the current branch's work: `git log origin/<base-branch>..HEAD`.

## 2. Gather facts (every repo/app in Project facts)

```bash
git log --after="<cutoff>" --no-merges --format='%h %ad %s' --date=short   # or: origin/<base-branch>..HEAD
git show <sha> --stat --format=   # when a message is vague, the files tell you what changed
```

Read `docs/task-plans/*/PROGRESS.md` run-log entries in the same window for context. No commits → say so and ask whether to skip today or draft a placeholder.

## 3. Write it

Same format as the pasted update, if there is one (header, `Project:` line, module headings, tone). Otherwise:

```
## Daily Status Update – <DD/MM/YYYY>

- **<Feature or task>** — one plain sentence about what was done.

**Time spent:** <ask, or omit>
```

- One bullet per shipped thing; group related commits under one bullet.
- Plain words: no file names, branch names, SHAs or jargon. Skip checks and links unless the user asks for a technical hand-off.
- Never claim something is done unless git or the run log shows it.

## 4. Confirm

Show the draft and ask "Anything to change before I save it?" On yes, save it to `log/standup-<YYYY-MM-DD>.md`.
