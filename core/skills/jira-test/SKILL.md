---
name: jira-test
description: Tests a Jira ticket after its PR is approved/merged. Builds the regression suite (Playwright, tagged @regression) by adding a test for every Expected Behaviour line that has none, runs the ticket's tests then the full regression, explains failures, and only with the user's OK posts results to Jira, moves the ticket to Done, or raises Bug tickets. Also sets up the GitHub Actions regression workflow once. Use for "/jira-test AOS-12", "test AOS-12", "run regression", "set up CI".
---

# Jira Test (regression)

Same rules as `jira-work`: ask every doubt, approval before PR / Jira comment / status change, cheapest worker agent, progress saved so anyone can resume.

`JIRA` = `python3 .claude/skills/jira-setup/scripts/jira.py`

## How the regression suite is organised (create on first run)
- Folder: `apps/web/e2e/regression/` (end-to-end tests drive the web app, which calls the API). Unit and component tests stay with Vitest inside each app.
- One spec file per ticket: `apps/web/e2e/regression/AOS-12-<short-title>.spec.ts`.
- One test per Expected Behaviour line; title = `AOS-12 <behaviour>`; tag `@regression`.
- Traceability = `grep -r "AOS-12" apps/*/e2e apps/*/tests apps/*/src` shows every test for a ticket.
- Full regression = `pnpm --filter academyos-web exec playwright test --grep @regression`.
- Tests run against the local stack (`pnpm dev` at the root, seeded database) at `http://lotus.localhost:3000`. Sign-in: `staff@lotus.local` / `AcademyOS-demo-2026` (from `pnpm db:seed`).

## Step 0 · Preconditions
`JIRA check` works; Playwright set up in `apps/web` (`pnpm --filter academyos-web exec playwright --version`). The repo doesn't have it yet: on the first run, ask before adding it (`pnpm --filter academyos-web add -D @playwright/test`, a `playwright.config.ts` with `baseURL: http://lotus.localhost:3000`, an `e2e` script, and `e2e/` excluded from Vitest), and do that as its own PR. Local API + database running (`pnpm dev`).

## Step 1 · Which ticket, and is it ready?
1. `JIRA get AOS-12`. Find its PR: `gh pr list --state all --search "AOS-12"`.
2. PR merged or approved? If not, tell the user and ask whether to test the PR branch anyway.
3. Check out the merged default branch (or the PR branch if the user said so). Resume support: if `.ai/work/AOS-12-test.md` exists, show its Next step and ask to continue.

## Step 2 · Coverage check
List each Expected Behaviour line → matching test (search `AOS-12` in tests). Show a table: behaviour · test · status (covered / missing).
Lines marked `(assumed)` or with an `Open question` → ask the user what the expected result is. **Expected results come from the ticket and the user, never from the code.**

## Step 3 · Add missing tests (ask first)
Show which tests will be added. On OK, dispatch a worker via Herdr CLI:
```bash
hc run --bg --name dev-test developer "Write missing regression tests for ticket <KEY> per .ai/work/<KEY>-test.md. Add tests only, do not alter product code. Run test suite to verify. Report completion."
hc wait dev-test
```
Save progress in `.ai/work/<KEY>-test.md` (same format as the jira-work template), commit on branch `<KEY>-tests` (`test(<module>): <what>` + footer `Refs: <KEY>`), push.

## Step 4 · Run
1. `pnpm --filter academyos-web exec playwright test --grep AOS-12` (the ticket's tests).
2. `pnpm --filter academyos-web exec playwright test --grep @regression` (everything, to catch what the change broke elsewhere).
3. `pnpm test` at the root (all Vitest suites).

## Step 5 · Explain failures
For each failing test classify: **Real bug** (app is wrong vs the ticket) · **Outdated test** (a later ticket legitimately changed the behaviour) · **Flaky** (passes on retry, timing) · **Environment** (server/data not ready). Show evidence (error line, screenshot/trace path). Propose a fix; don't apply app-code fixes here, those go through `jira-work`.

## Step 6 · Report (ask before each action)
- New tests → PR `test(<module>): regression tests (AOS-12)` (show title/body, ask, `gh pr create`).
- Jira comment on AOS-12: coverage table summary, ticket tests pass/fail, full regression pass/fail, PR link. Ask, then `JIRA comment`.
- All green → ask, then `JIRA move AOS-12 "Done"` (workflow: To Do → In Progress → Dev Completed → Deployed → Done; if the team requires Deployed first, follow that order).
- Real bugs → draft one Bug per bug (Steps to reproduce, Expected, Actual, failing test name, linked to AOS-12), show, ask, then `JIRA create ... --type Bug`.

## One-time: CI so regression runs automatically
If `.github/workflows/ci.yml` has no e2e job, offer to add one from `.claude/skills/jira-test/ci/regression.yml`:
1. Adapt install/build/start commands to the repo (package manager, how the app starts, env vars); ask about secrets/test database.
2. Show the final file, ask, then add it in its own PR. Explain: runs on every PR (blocks merge when red, once branch protection requires it) and after every merge to main.

## Output style
Short tables. Full text only for things the user must approve.
