---
name: jira-ticket
description: Creates Jira tickets in the AcademyOS house format. Input is either a task/description in plain words (drafts a precise story, shows it, creates after approval) or story IDs / a range / an epic from docs/stories (e.g. "US-010 to US-012", "US-040,US-045", "EP-02"). Use when the user says "create jira ticket", "add to jira", "push stories US-x..y", "/jira-ticket".
---

# Jira Ticket Creator

Creates tickets with the token-efficient CLI. Never create anything without the user's explicit "yes".

`JIRA` = `python3 .claude/skills/jira-setup/scripts/jira.py`
Stories source: one generator per role in `docs/stories/` (`gen_stories*.py`, made by `/user-stories`) → `docs/stories/<role>-jira.csv`. Created keys: `<role>-jira.keys.json` next to it. Find which CSV holds a story ID with `grep -l '^US-010,' docs/stories/*-jira.csv`.

## Step 0 · Connection
Run `JIRA check`. If it fails, tell the user to run `/jira-setup` and stop.

## Step 1 · Work out the input type
| Input looks like | Mode |
|---|---|
| `US-010`, `US-010,US-012`, `US-010 to US-015`, `US-010..015` | **A · Existing stories** |
| `EP-03` (an epic) | **A · Existing stories** (whole epic) |
| Plain words: a task, bug, feature or pasted description | **B · New ticket** |
If unclear, ask one question.

## Mode A · Existing stories
1. Expand ranges to exact IDs (`US-010 to US-012` → `US-010,US-011,US-012`). Only IDs that exist in the CSV count.
2. Read `<role>-jira.keys.json`; drop IDs already created and say which (with their Jira keys).
3. Show a short table: ID · title · priority · epic, and for UI stories ask for their Figma frame links (no Figma access → `/figma-setup` first); after import add them with `JIRA update AOS-xx --desc-file` (append a `Design:` line), and note that the parent epic is created too if missing.
4. Ask: "Create these N tickets in AOS?" Wait for yes.
5. Run `JIRA import docs/stories/<role>-jira.csv --ids US-010,US-011` (or `--only EP-03` for a whole epic).
6. Reply with the ID → Jira key table from the output.

## Mode B · New ticket from a task or description
1. Read only what you need: grep `docs/01-requirements-understanding.md`, `docs/03-updated-requirements.md`, `docs/04-architecture.md` for the screen, fields, FR/BR/CR IDs related to the task. Never invent rules; anything not in the docs is tagged `(assumed)`.
2. Split it: **one function per ticket** (list, add, edit, view, deactivate are separate). If the task covers several functions, propose several tickets.
3. **UI ticket (a screen, form, dialog or visible change)?** Ask for the Figma frame link (right-click the frame → Copy link to selection; must contain `node-id=`). Figma access: MCP tools `mcp__figma__*` if available (ToolSearch "figma"), else `FIGMA check` (`FIGMA` = `python3 .claude/skills/figma-setup/scripts/figma.py`). Neither works → tell the user to run `/figma-setup` first and wait. Then open the link (`mcp__figma__get_screenshot`, or `FIGMA image "<link>" <scratchpad>/f.png` and Read it) to confirm it opens and matches the screen; mention the frame name in the draft. If there is no Figma frame for it, write `Design: none, reuse existing components of <similar screen>` (HTML prototype is the source of truth).
4. Ask only what changes the ticket (max 3 questions in one message): type (Story / Task / Bug), priority (Highest / High / Medium / Low), parent epic key (e.g. AOS-1) if not obvious, role if not obvious.
5. Draft each ticket in the house format below and show it.
6. Ask: "Create this in AOS?" Wait for yes; apply any edits first.
7. Write the description to a temp file in the scratchpad, then run
   `JIRA create "<Title>" --type Story --priority High --parent AOS-1 --desc-file <file>`
8. Reply with the new key(s). If it came from a docs story ID, also say so.

### House format (description body)
```
Description
Currently, <what the user can't do / the problem>.

Business Requirement
<what the system should allow, one or two lines>
Role: <role> · Screen: <SCR-xx name>

Fields
- <Field>* (<rule>)        ← * = required; omit section if no form

Expected Behaviour
- <precise, testable rule: input → result>
- <limits, validation, errors, notifications, audit>
- Only data of the admin's own academy is shown or changed (tenant isolation).
- Branch picker appears only when the academy has 2+ branches (CR-25, BR-44).

Out of scope
- <what this ticket does not cover>   ← optional

Design: <Figma frame link> (<frame name>)   ← required for UI tickets; several lines for several states

Source: <FR/BR/CR/SCR/AD ids>
Depends on: <ticket>                   ← optional
Open question: <Q-xx / GAP-xx>         ← optional
```
Lines starting `- ` become bullets in Jira; other lines become paragraphs.
Title: verb first, short, e.g. "Add branch", "Reject make-up request". Bugs: Description = steps to reproduce, Expected vs Actual.

## Rules
- Precise enough for an AI to build it: exact fields, limits, error texts, which screen, what is out of scope.
- Never create duplicates: for Mode A check the keys file; for Mode B search titles with `JIRA mine` is not enough, so ask the user if a similar ticket may exist when the title matches a docs story.
- Keep chat output short: tables and keys, not full descriptions, unless showing a draft for approval.
