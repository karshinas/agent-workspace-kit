---
name: status-update
description: Summarise work done on the current branch — what was implemented, checks run, blockers, and relevant links. Use before handing off for review or when sending a progress update.
---

# Status update

## 1. Gather facts

```bash
cd <frontend|backend>
git log origin/development..HEAD --oneline
git diff origin/development...HEAD --stat
```

Read the work log at `/fcm/log/<branch>/log.md` if it exists.

If the user pastes a previous status update, use it to determine the cutoff — only include work done **after** that update.

## 2. Output format

Produce a Slack-ready message in this style:

```
## Daily Status Update – <DD/MM/YYYY>

- <Bold feature or task name> — one sentence describing what was done.
- <Bold feature or task name> — one sentence describing what was done.
...

**Time spent:** <N> hr
```

Rules:
- Each bullet is one shipped thing — a feature, fix, or meaningful task. Group related sub-items into one bullet.
- Bold only the feature/task name at the start of the bullet, not the description.
- Use plain language, no jargon, no file names, no branch names.
- Omit checks, migrations, blockers, and links — this is a human-readable progress summary, not a technical report.
- Do not include items already covered by a pasted previous update.
- Keep it factual. Do not claim something is done unless git log or the work log confirms it.
