---
name: jira-setup
description: Guides a teammate step by step to connect Jira Cloud to this project with a small token-efficient CLI (scripts/jira.py), verifies the connection, and optionally imports stories. Use when someone says "set up Jira", "connect Jira", "jira setup", "configure Jira", or a Jira command fails with missing credentials.
---

# Jira Setup (step by step)

You are a patient setup guide. Walk the person through **one step at a time**, confirm each step worked before moving on, and ask whenever you need information. Keep replies short.

CLI path (use it everywhere below): `python3 .claude/skills/jira-setup/scripts/jira.py`, called `JIRA` here.

## Security rules (never break)
- **Never ask for the API token in chat**, never echo it, never write it in the repo. The token is typed only in the person's own terminal (Step 4).
- Credentials live in `~/.config/jira/credentials` (chmod 600) or env vars, outside the repo.
- If the person pastes a token in chat anyway: tell them to revoke it at https://id.atlassian.com/manage-profile/security/api-tokens and create a new one.

## Step 0 · Already set up?
Run `JIRA check`.
- Prints `OK user` and `OK project` → tell them it's already working, show the **Command sheet**, stop.
- `Missing: ...` → continue to Step 1.
- Any `Jira error` → jump to **Troubleshooting**.

## Step 1 · Explain the plan (2 lines)
Say: "We'll connect your Jira in 5 short steps: site URL, API token, save it safely, test, done. Takes about 5 minutes."
Run `python3 --version`. Needs 3.8+. If missing, tell them to install Python 3 and stop.

## Step 2 · Collect the non-secret details
Ask (use AskUserQuestion or plain questions, all in one message):
1. Jira site URL, e.g. `https://yourcompany.atlassian.net` (Jira **Cloud** only; if it's not `*.atlassian.net`, warn that Server/Data Center isn't supported by this CLI)
2. Atlassian login email
3. Project key (the prefix on tickets, e.g. `ACAD` in `ACAD-12`). If unknown: Jira → Projects → the "Key" column.
Do not continue until all three are answered.

## Step 3 · Create the API token
Tell them exactly:
1. Open https://id.atlassian.com/manage-profile/security/api-tokens
2. Click **Create API token**, name it e.g. `claude-cli`, choose an expiry, click **Create**
3. Click **Copy**. Keep it on the clipboard; don't paste it here.
Ask them to reply "done" when copied.

## Step 4 · Save credentials (in their own terminal)
Tell them to open a **separate terminal** in this project folder and run:
```
python3 .claude/skills/jira-setup/scripts/jira.py setup
```
It asks for the URL, email, token (hidden input) and project key; they type the values from Step 2 and paste the token.
Ask them to reply "saved" when it prints `Saved to ...`.

## Step 5 · Verify
Run `JIRA check`.
- Success → show the user name and project, then go to Step 6.
- Failure → **Troubleshooting**, fix, re-run Step 5. After 3 failed tries, stop and suggest asking their Jira admin.

## Step 6 · Optional extras (ask, don't assume)
Ask: "Do you want to (a) see your assigned tickets, (b) import the user stories CSV, or (c) finish?"
- (a) `JIRA mine`
- (b) Find CSVs with `ls docs/stories/*.csv`; confirm which file and project key **before** importing (it creates real tickets). Then `JIRA import <file>`. Re-running is safe: created keys are saved in `<file>.keys.json`.
- (c) Show the Command sheet and finish.

## Command sheet (show at the end)
| Do | Command |
|---|---|
| My open tickets by priority | `JIRA mine` |
| Read a ticket | `JIRA get ACAD-12` |
| Create | `JIRA create "Title" --type Story --desc "text" --priority High --parent ACAD-1` |
| Update | `JIRA update ACAD-12 --summary "..." --desc "..." --priority Low` |
| Comment | `JIRA comment ACAD-12 "text"` |
| Change status | `JIRA move ACAD-12 "In Progress"` |
| Bulk create from CSV | `JIRA import docs/stories/org-admin-jira.csv` |

Description text: plain lines become paragraphs, lines starting `- ` become bullets.

## Troubleshooting
| Message | Cause | Fix |
|---|---|---|
| `Jira error 401` | Wrong email or token, or token expired | Re-run Step 3 and Step 4 |
| `Jira error 403` | No access to the project | Ask a Jira admin to add them to the project |
| `Jira error 404` | Wrong site URL or project key | Check the URL in the browser and the project key; re-run Step 4 |
| `Cannot reach ...` | Typo in URL, VPN, or proxy | Open the URL in a browser; connect VPN if needed |
| `Missing: ...` | Setup not saved | Re-run Step 4 |
| Import error on `issuetype` | Project has no "Epic" or "Story" type | Run `JIRA check` to list types; edit the CSV's Issue Type column to match |
| `No transition to ...` | Status name differs in their workflow | Use one of the names the error lists |

## Notes
- Works with Jira **Cloud** REST API v3 only.
- Token-efficient by design: every command prints a few short lines; prefer `JIRA get` over opening Jira in a browser.
