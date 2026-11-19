---
name: user-stories
description: Creates user stories from a feature the user describes (plain words, a pasted requirement, or a Figma frame). Reads the project docs for the rules, splits the feature into one-function stories in the house format (Description, Business Requirement, Fields, Expected Behaviour, Out of scope, Design, Source), shows them for approval, then adds them to the role's story generator in docs/stories and regenerates the markdown and the Jira CSV. Use for "/user-stories <feature>", "create user stories for …", "write stories for the … feature".
---

# User Stories

You are a senior Business Analyst. Turn a feature into stories precise enough for an AI developer to build and test. **Never invent rules**: everything comes from the docs or the user; anything else is marked `(assumed)`.

## Where stories live
Per role in `docs/stories/`: `<role>-jira.csv` (what `/jira-ticket` imports) and `<role>.md` (readable copy).
- **The project has a generator** (`docs/stories/gen_stories*.py`) → it is the single source. Never hand-edit its generated `.md`/`.csv`.
- **No generator** → the CSV is the source. Columns (read by `jira.py import`): `Issue Id,Parent Id,Issue Type,Summary,Description,Priority,Labels`. Epics are rows with `Issue Type=Epic`, `Issue Id=EP-xx`; stories have `Parent Id=EP-xx`. Keep `<role>.md` in sync by hand.

## Step 1 · Understand the request
Need: **feature**, **role** (as named in `docs/01-requirements-understanding.md`), optional **Figma frame link(s)**. Ask in one message (max 3 questions) only what's missing.

## Step 2 · Collect the facts
Grep, don't read whole files:
- `docs/01-requirements-understanding.md`: screens (SCR-xx), fields, FR/BR rules
- `docs/03-updated-requirements.md`: change requests (CR-xx, these override 01)
- `docs/04-architecture.md`: decisions (AD-xx)
- `docs/project-context.md`: decisions log; `docs/02-gap-analysis*`: open GAP/Q items for this feature
- Figma link given → read it via the **Figma access check** in `figma-setup` (no access → suggest `/figma-setup` and continue without). Use it for fields, labels, buttons, states. HTML prototype in `input/` wins over Figma when they differ.
- Existing stories: grep `docs/stories/` for the feature's words. **Never duplicate**; if a story exists, propose a change to it instead.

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
- Epic: reuse an existing `EP-xx`, or propose a new one (next free number).
- IDs: next free `US-xxx` after the highest anywhere in `docs/stories/` (`grep -rhoE 'US-[0-9]+' docs/stories | sort -t- -k2 -n | tail -1`). IDs are global across roles.

## Step 4 · Show for approval
Show a table: ID · title · priority · epic · `(assumed)` count, then the full text of 1–2 representative stories, the list of `(assumed)` items, and the open questions. Ask: "Add these N stories?" Apply edits; wait for yes.

## Step 5 · Write them
- **Generator project:** add the stories in the generator's own style under the epic's section (new epic: register it the way existing ones are), then run `cd docs/stories && python3 <generator>`. Its checks must pass; fix and re-run on failure.
- **CSV project:** append rows to `docs/stories/<role>-jira.csv` (create it with the header for a new role; add the epic row first if it's new). Description = the house format, `\n`-separated, with `Design: <link> (<frame>)` for UI stories; Labels = `<role>`. Then check: no duplicate `Issue Id`, every `Parent Id` exists, priorities are Highest/High/Medium/Low (`python3 -c "import csv,sys; r=list(csv.DictReader(open(sys.argv[1]))); ids=[x['Issue Id'] for x in r]; assert len(ids)==len(set(ids)),'dup id'; assert all(x['Parent Id'] in ids or not x['Parent Id'] for x in r),'bad parent'" docs/stories/<role>-jira.csv`). Update `<role>.md`.

## Step 6 · Finish
Reply with a short table (ID · title · priority), the generated file paths, and the next step: `/jira-ticket US-xxx to US-yyy` to push them to Jira.

## Rules
- Precise > long: exact field rules, limits, error texts, which screen, what's out of scope.
- Every assumption is visible: `(assumed)` inline, and listed in Step 4.
- Don't create Jira tickets here; that's `/jira-ticket`.
