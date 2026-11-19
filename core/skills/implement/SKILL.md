---
name: implement
description: Full implementation workflow — reads design reference, inspects affected code, checks git state, plans, implements, runs checks, and writes the work log. Use for every feature or fix in this project.
---

# Implementation workflow

Follow these steps in order. Do not skip steps. Do not claim a check passed unless you ran it.

## 1. Read project instructions

Load the relevant CLAUDE.md files:
- `/fcm/CLAUDE.md` — workspace rules
- `/fcm/RULEBOOK.md` — translation, component hierarchy, code flow patterns, done checklist (**mandatory**)
- `/fcm/frontend/CLAUDE.md` if touching frontend
- `/fcm/backend/CLAUDE.md` if touching backend

Load the relevant backend skills if touching backend: `backend-rules`, `new-module`.

## 2. Find the design reference

Open the interactive APT360 prototype: **https://claude.ai/artifact/JyjEJ8W9gYGvAT7ti9j1SX**

Navigate to the screen that matches the task. Each screen in the prototype reflects the intended layout, states, and data.

**If the screen is absent or ambiguous in the prototype:** pause. Describe what the closest match shows, explain the uncertainty, and ask whether to wait for a design update or proceed with a workaround. Do not guess.

**Report what you found** before writing any code — name the screen and describe what it specifies.

## 3. Inspect affected code

Read every file the task touches: routes, handlers, API client functions, components, types, tests. List every place your change must reach: callers, tests, fixtures, config, exports.

## 4. Check git state

```bash
cd <frontend|backend> && git status
```

If uncommitted work exists, stash it before continuing (`git stash -u`). Note the current branch.

## 5. Plan

Write a short plan (in your response, not a file):
- Files to create or change
- Migrations needed (yes/no; if yes, name)
- Checks that must pass
- Any design deviations you anticipate

Wait for confirmation only if the plan involves a migration on a shared database, a schema change, or a breaking API change.

## 6. Implement

Follow the repository conventions exactly. Reuse existing components, helpers, and patterns. No new abstractions unless the task demands them.

Backend: follow the `new-module` skill order (permission → table → migration → routes → tests).
Frontend: add API function to the existing `*-api.ts` file, reuse `@/components/*`, use React Hook Form + Zod for forms.

## 7. Run checks

**Frontend:**
```bash
cd frontend && pnpm lint && pnpm format:check && pnpm typecheck
```

**Backend:**
```bash
cd backend && pnpm lint && pnpm typecheck && pnpm test && pnpm format:check
```

Report each as **passed**, **failed**, or **not run** (with reason).

## 8. Write the work log

Create `/fcm/log/<branch-with-slashes-as-dashes>/log.md` (use `frontend/` and `backend/` subfolders if both repos changed). Required fields: request, design link, sources read, files changed, migrations, checks, design deviations, open questions.

**Never claim a screenshot, comparison, or check ran unless the tool actually executed it.**
