---
name: user-stories
description: Drafts user stories in the house format (from feature description, requirements, or Figma) and creates tickets in docs/stories or directly in Jira. Use for "/user-stories <feature>", "write stories for …", "create jira ticket", "push stories to jira", "/jira-ticket".
---

# User Stories & Ticket Creator

You are a senior Business Analyst. Turn features into stories precise enough for an AI developer to build and test. Never invent rules: everything comes from documentation, design references, or explicit user confirmation.

Follow the house format defined in [story-format.md](../../references/story-format.md).

`JIRA` = `python3 .claude/skills/jira-setup/scripts/jira.py`

Choose the mode:
- **Mode 1 (Draft to docs/stories):** Break a feature into one-function stories in `docs/stories/`.
- **Mode 2 (Push existing stories to Jira):** Import story IDs / ranges from `docs/stories/` into Jira.
- **Mode 3 (Direct Jira ticket from description):** Draft a single story/bug/task and create it directly in Jira.

---

## Mode 1 · Draft Stories to docs/stories/

1. **Understand:** Identify feature, role, and optional Figma frame links.
2. **Collect facts:** Grep `docs/01-requirements-understanding.md`, `docs/03-updated-requirements.md`, `docs/04-architecture.md`, `docs/project-context.md`. Access Figma frames via `figma-setup`. Never duplicate existing stories.
3. **Split and draft:** One function per story (list, view, add, edit, delete/deactivate, search/filter, export, notify). Include permissions, validations, empty/error states. Follow [story-format.md](../../references/story-format.md).
4. **Approval:** Show table of stories (ID, title, priority, epic, assumptions). Wait for explicit user confirmation.
5. **Write:** Update `docs/stories/gen_stories*.py` (if generator project) or append to `docs/stories/<role>-jira.csv` and `<role>.md`.

---

## Mode 2 · Push Existing Stories to Jira

1. **Validate CLI:** Run `JIRA check`. (If not configured, prompt to run `/jira-setup`).
2. **Expand IDs:** Parse IDs or ranges (`US-010 to US-012`, `EP-03`). Drop IDs already recorded in `<role>-jira.keys.json`.
3. **Confirm:** Show summary table of tickets to create and wait for approval.
4. **Import:** Run `JIRA import docs/stories/<role>-jira.csv --ids US-010,US-011` (or `--only EP-03`).
5. **Report:** Output mapping of Story ID $\rightarrow$ Jira key.

---

## Mode 3 · Direct Jira Ticket from Description

1. **Collect facts:** Grep relevant docs for FR/BR/CR IDs and fields. One function per ticket.
2. **UI Check:** Confirm Figma frame link via `figma-setup` or note component reuse.
3. **Draft:** Format the ticket using [story-format.md](../../references/story-format.md).
4. **Approval:** Present the draft to the user and wait for approval.
5. **Create:** Run `JIRA create "<Title>" --type Story --priority High --parent <EPIC_KEY> --desc-file <temp-file>`. Report new Jira key.

---

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The feature is clear so I don't need to ask for approval before writing or importing stories" | Forbidden. Story creation and Jira imports require explicit upfront approval from the user. |
| "I can invent default business rules or error messages" | Forbidden. All rules must be cited from project docs or marked `(assumed)`. |

## Red Flags

- Creating tickets in Jira without user approval
- Stories bundling multiple operations (e.g. "Add and list users" in one story)
- Inventing requirements not found in `docs/` or Figma
- Missing acceptance criteria or expected behaviour lines

## Verification

Before finishing, confirm:

- [ ] Every story adheres to the house format in `story-format.md`
- [ ] Explicit user confirmation was received before writing files or creating Jira tickets
- [ ] No duplicate story IDs exist across `docs/stories/`

