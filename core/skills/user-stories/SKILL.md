---
name: user-stories
description: Creates AcademyOS user stories from a feature the user describes (plain words, a pasted requirement, or a Figma frame). Reads the project docs for the rules, splits the feature into one-function stories in the house format (Description, Business Requirement, Fields, Expected Behaviour, Out of scope, Design, Source), shows them for approval, then adds them to the role's story generator in docs/stories and regenerates the markdown and the Jira CSV. Use for "/user-stories <feature>", "create user stories for …", "write stories for the … feature".
---

# User Stories

You are a senior Business Analyst. Turn a feature into stories precise enough for an AI developer to build and test. **Never invent rules**: everything comes from the docs or the user; anything else is marked `(assumed)`.

## Where stories live
One generator per role in `docs/stories/` is the single source; never edit the generated `.md` or `.csv` by hand.

| Role | Generator | Writes |
|---|---|---|
| Academy (Org) Admin | `gen_stories.py` | `docs/06-user-stories-org-admin.md`, `org-admin-jira.csv` |
| other role | `gen_stories_<role>.py` (create it, see Step 5) | `docs/0x-user-stories-<role>.md`, `<role>-jira.csv` |

## Step 1 · Understand the request
Need: **feature**, **role** (Org Admin, SaaS Admin, Instructor, Student/Parent …), optional **Figma frame link(s)**. Ask in one message (max 3 questions) only what's missing.

## Step 2 · Collect the facts
Grep, don't read whole files:
- `docs/01-requirements-understanding.md`: screens (SCR-xx), fields, FR/BR rules
- `docs/03-updated-requirements.md`: change requests (CR-xx, these override 01)
- `docs/04-architecture.md`: decisions (AD-xx)
- `docs/project-context.md`: decisions log; `docs/02-gap-analysis*`: open GAP/Q items for this feature
- Figma link given → read it (MCP `mcp__figma__*` if available, else `python3 .claude/skills/figma-setup/scripts/figma.py node "<link>"`; no access → suggest `/figma-setup`, continue without). Use it for fields, labels, buttons, states. HTML prototype in `input/` wins over Figma when they differ.
- Existing stories: grep the generator for the feature's words. **Never duplicate**; if a story exists, propose a change to it instead.

## Step 3 · Split and draft
- **One function per story**: list, view, add, edit, delete/deactivate, search/filter, export, notify are separate.
- Also check what the feature needs around it: permissions, empty/error states, validation, notifications, audit, money rules. Add stories or behaviour lines for them.
- Each story:
  - **Title**: verb first, short ("Add batch", "Filter students by branch").
  - **Problem** → "Currently, …". **Need** → what the system allows.
  - **Screen**: SCR-id + name.
  - **Fields**: `Name* (rule)`, where * = required.
  - **Expected Behaviour**: testable lines, `input/action → result`, with exact limits and error texts.
  - **Out of scope**, **Depends on** (story or epic id), **Open question** (GAP/Q id), **Design** (Figma frame link, UI stories only), **Source** (FR/BR/CR/SCR/AD ids).
- Priority: Highest = first slice / blocks others · High = core setup · Medium = daily operations · Low = later.
- Epic: use an existing one in the generator's `EPICS`, or propose a new `EP-xx` (next free number).
- IDs: next free `US-xxx` after the highest in that generator (`grep -o '"US-[0-9]*"' <gen> | sort | tail -1`).

## Step 4 · Show for approval
Show a table: ID · title · priority · epic · `(assumed)` count, then the full text of 1–2 representative stories, the list of `(assumed)` items, and the open questions. Ask: "Add these N stories?" Apply edits; wait for yes.

## Step 5 · Write them
- **Existing role:** add `st(...)` calls under the epic's `# ---- EP-xx ----` section of the generator (new epic: add it to `EPICS` and a section). Use the same call style as the stories around it; `design="<link> (<frame name>)"` for UI stories.
- **New role:** copy `gen_stories.py` to `gen_stories_<role>.py`. Change `ROLE`, `COMMON` (tenant rule stays; drop branch-picker if it doesn't apply), `EPICS`, the docstring, the output file names (`06-…org-admin.md` → next free `0x-user-stories-<role>.md`, `org-admin-jira.csv` → `<role>-jira.csv`), the label `org-admin` → `<role>`, and the epic text "Org Admin stories for". Delete all copied `st(...)` calls, then add the new ones. Story IDs continue globally, after the highest US id in any generator.
- Run `cd docs/stories && python3 <generator>`. Its checks must pass (unique ids, known epics, valid priority and dependencies). Fix and re-run on failure.

## Step 6 · Finish
Reply with a short table (ID · title · priority), the generated file paths, and the next step: `/jira-ticket US-xxx to US-yyy` to push them to Jira.

## Rules
- Precise > long: exact field rules, limits, error texts, which screen, what's out of scope.
- Every assumption is visible: `(assumed)` inline, and listed in Step 4.
- Don't create Jira tickets here; that's `/jira-ticket`.
