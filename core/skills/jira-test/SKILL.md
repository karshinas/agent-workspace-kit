---
name: jira-test
description: Tests a Jira ticket after its PR is approved or merged. Grows the Playwright regression suite (tagged @regression) by adding a test for every Expected Behaviour line that has none, runs the ticket's tests and then the full regression, explains failures, and only with the user's OK posts results to Jira, moves the ticket to Done, or raises Bug tickets. Also sets up the CI regression workflow once. Use for "/jira-test KEY-12", "test KEY-12", "run regression", "set up CI".
---

# Jira Test (regression)

Same rules as `jira-work`: ask every doubt; approval before any PR, Jira comment or status change; cheapest worker model; progress saved so anyone can resume (`docs/task-plans/<KEY>/test.md`, same format as `jira-work/progress-template.md`). Workers follow `herdr-protocol`.

`JIRA` = `python3 .claude/skills/jira-setup/scripts/jira.py` · `<web>` = the web app from `AGENTS.md` → Project facts; its local URL and test login come from there too.

## The suite (created on first run)

- Folder: `<web>/e2e/regression/`, one spec per ticket: `<KEY>-<short-title>.spec.ts`. Unit/component tests stay with the app's unit runner.
- One test per Expected Behaviour line; title `<KEY> <behaviour>`; tag `@regression`.
- Traceability: `git grep -l "<KEY>"` lists every test for a ticket.
- Full regression: `<pm> --filter <web> exec playwright test --grep @regression` (or `npx playwright test --grep @regression` inside `<web>`).

## Step 0 · Preconditions

`JIRA check` passes; Playwright is installed in `<web>` (`npx playwright --version`). Not installed yet → on the first run, ask before adding it: `@playwright/test`, a `playwright.config.ts` with `baseURL` = the local URL, an `e2e` script, `e2e/` excluded from the unit runner. Do that as its own PR. The local stack is running.

## Step 1 · Which ticket, and is it ready?

1. `JIRA get <KEY>`; find its PR: `gh pr list --state all --search "<KEY>"`.
2. Not merged or approved → tell the user and ask whether to test the PR branch anyway.
3. Check out the base branch (or the PR branch, if they said so). `test.md` exists → show its **Next** and ask to continue.

## Step 2 · Coverage

Table: Expected Behaviour line · matching test · covered / missing. Lines marked `(assumed)` or with an open question → ask the user what should happen. **Expected results come from the ticket and the user, never from the code.**

## Step 3 · Add missing tests (ask first)

Show which tests you'll add. On OK spawn `developer` (`dev-test-<KEY>`): "Write the missing regression tests listed in docs/task-plans/<KEY>/test.md. Tests only, no product code. Run them." Commit on `<KEY>-tests` (`test(<module>): …` + `Refs: <KEY>`).

## Step 4 · Run

1. The ticket's tests: `… playwright test --grep <KEY>`.
2. The full regression: `… playwright test --grep @regression` (catches what the change broke elsewhere).
3. The project's unit test command.

## Step 5 · Explain failures

Classify each one: **Real bug** (the app is wrong vs. the ticket) · **Outdated test** (a later ticket legitimately changed the behaviour) · **Flaky** (passes on retry) · **Environment** (server or data not ready). Show evidence (error line, trace/screenshot path) and propose a fix. App-code fixes go through `jira-work`, not here.

## Step 6 · Report (ask before each action)

- New tests → PR `test(<module>): regression tests (<KEY>)`.
- Jira comment: coverage summary, ticket tests and full regression pass/fail, PR link.
- All green → `JIRA move <KEY> "Done"` (if the workflow requires `Deployed` first, follow it).
- Real bugs → one Bug per bug (steps, expected, actual, failing test, linked to <KEY>) → show, ask, `JIRA create … --type Bug`.

## One-time: CI

The CI workflow has no e2e job → offer `ci/regression.yml` from this folder. Fill in every `ADAPT:` line (package manager, DB service, env vars, start command), ask about secrets and the test database, show the final file, and add it in its own PR. It runs on every PR (it blocks merges once branch protection requires it) and on every merge to the base branch.

Output style: short tables; full text only for things the user must approve.
