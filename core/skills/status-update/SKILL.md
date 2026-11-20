---
name: status-update
description: Writes a human-readable progress update from git history — either today's daily standup (after yesterday's cutoff) or a branch hand-off summary. Facts only from git log and task PROGRESS.md logs. Use for "daily status", "standup", "daily update", "what did I do today", "summarise this branch", "/daily-standup".
---

# Status Update

Project values come from `AGENTS.md` → Project facts.

Choose the mode based on the user's ask:
- **Mode A (Daily Standup):** for daily updates. If yesterday's update is not pasted, ask: *"Paste yesterday's update, or tell me the date to start from."* Its date is the cutoff, and its format is the template. Saves to `log/standup-<YYYY-MM-DD>.md`.
- **Mode B (Branch Hand-Off Summary):** summarizes work on the current branch (`git log origin/<base-branch>..HEAD`).

---

## 1. Scope & Cutoff
- **Pasted previous update:** cutoff is `--after="<YYYY-MM-DD> 23:59"`.
- **Branch summary:** git commits via `origin/<base-branch>..HEAD`.

## 2. Gather facts (every repo/app in Project facts)
```bash
git log --after="<cutoff>" --no-merges --format='%h %ad %s' --date=short   # or origin/<base-branch>..HEAD
git show <sha> --stat --format=
```
Read `docs/task-plans/*/PROGRESS.md` run-log entries in the same window for context. No commits → say so; ask whether to skip or draft a placeholder.

## 3. Write it
Format matches the template if provided; otherwise:
```markdown
## Daily Status Update – <DD/MM/YYYY>

- **<Feature or task>** — one plain sentence about what was done.

**Time spent:** <ask, or omit>
```
- Group related commits under one bullet.
- Plain words: no file names, branch names, SHAs or jargon unless technical hand-off requested.
- Never claim something is done unless git or the run log confirms it.

## 4. Confirm & Save
Show the draft and ask: *"Anything to change before I save it?"* On confirmation, save to `log/standup-<YYYY-MM-DD>.md`.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "I remember what was done today, so I can skip running git log" | Forbidden. Updates must be grounded exclusively in verified git commits and PROGRESS.md entries. |
| "A commit message is vague so I will guess the feature" | Forbidden. Run `git show <sha> --stat` to inspect files or ask the user. |

## Red Flags

- Listing tasks that do not appear in git log or PROGRESS.md
- Inventing dates or time estimates without user input
- Overwriting existing standup logs without confirmation

## Verification

Before declaring status update complete, confirm:

- [ ] Every listed item corresponds to actual git commits or logged tasks
- [ ] Draft was shown to the user before saving
- [ ] Saved in `log/standup-<YYYY-MM-DD>.md` if user confirmed

