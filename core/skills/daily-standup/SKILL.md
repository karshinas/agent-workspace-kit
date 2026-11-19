---
name: daily-standup
description: Generate today's daily status update by reading commits made after yesterday's update, then producing a new update in the same format. Invoke with yesterday's status pasted in the message.
---

# Daily standup

The user will paste yesterday's status update. Your job: find commits made after it, understand what changed, and write today's update in the same format.

## 1. Parse the date from yesterday's update

Read the date line (e.g. `Daily Status Update – 28/10/2026`). All commits **after** that date's end (i.e. from midnight of the next day onward) are today's scope.

If no date is found, ask the user what date yesterday's update covers before continuing.

## 2. Collect commits from both repos

Run in both `frontend/` and `backend/`:

```bash
cd frontend
git log --after="<yesterday-date> 23:59" --oneline --no-merges
cd ../backend
git log --after="<yesterday-date> 23:59" --oneline --no-merges
```

Use the ISO date format for `--after`, e.g. `2026-10-28 23:59`.

If the log is empty in a repo, that repo has no new work today.

## 3. Read the commits in detail

For each commit SHA from step 2, run:

```bash
git show <sha> --stat --no-patch
```

Group related commits by feature/module (e.g. "Member Import", "Unit Export"). Use commit messages and file paths to infer the grouping.

Read the log at `/fcm/log/<current-branch>/log.md` if it exists for extra context.

## 4. Write the new status update

Mirror the **exact format and tone** of yesterday's update:

- Same header line: `Daily Status Update – <today's date in DD/MM/YYYY>`
- Same `Project:` line
- Group changes under the same module headings that appeared in yesterday's update, adding new ones if needed
- Each bullet: `<Backend|Frontend|scope>: <one sentence of what was done>`
- End with `Time Spent: <ask user or omit if unknown>`

Do not invent details. If a commit message is ambiguous, describe what the changed files suggest.

If there are no commits since yesterday's update, say so plainly and ask the user if they want to draft a placeholder or skip today.

## 5. Present and offer to save

Show the draft. Ask: "Does this look right? Any changes before I save it?"

If the user confirms, save to `/fcm/log/<branch>/standup-<today-date>.md`.
