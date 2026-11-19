---
name: daily-standup
description: Writes today's daily standup from git history in the team's format. Ask for (or use) yesterday's pasted update as the cutoff and template, list only work after it, in plain words, and save it to log/. Use for "/daily-standup", "standup", "daily update", "what did I do today". For a branch hand-off summary use status-update.
---

# Daily Standup

This is the standup mode of `status-update`, as its own command.

1. If the user hasn't pasted yesterday's update, ask for it in one line: *"Paste yesterday's update, or tell me the date to start from."* Its date is the cutoff, and its layout is the template.
2. Follow `status-update` steps 2–4 with that cutoff. Cover every repo in Project facts. Write plain words: no SHAs, file names or jargon. Claim nothing that git or a run log doesn't show.
3. Save to `log/standup-<YYYY-MM-DD>.md` once the user confirms.
