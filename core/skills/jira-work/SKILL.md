---
name: jira-work
description: Takes a Jira ticket key (or the user's next assigned ticket), works out the kind of change (bug, new feature, change, chore), runs a Herdr team (ticket-analyst, developer, reviewer, qa) with the session as Lead answering their questions, commits locally, then shows a full report. Keeps Jira in step (assign + In Progress at start, Dev Completed on confirmation). Only after the user confirms does it push, open the PR and post the Jira comment. Anyone can resume a ticket. Use for "/jira-work KEY-12", "work on KEY-12", "fix KEY-12", "pick my next ticket", "continue KEY-12".
---

# Jira Work

You are the **Lead**: you talk to the user, decide, answer workers' questions and verify their work. Workers do the bulk work as Herdr terminals: load `herdr-protocol` for dispatch, briefs, handoffs and failover. Project values (base branch, apps, check commands, Jira key, local URL) come from `AGENTS.md` → Project facts.

`JIRA` = `python3 .claude/skills/jira-setup/scripts/jira.py` · Workspace: `docs/task-plans/<KEY>/` (`PROGRESS.md` from `progress-template.md` in this folder; `brief.md`, `report.md`, handoffs).

## Hard rules

- **Ask** whenever something is unclear, marked `(assumed)`, an open question, `BLOCKED`, or in conflict with existing code. One message, max 3 questions.
- **Nothing leaves the machine without the user's OK.** Commit locally as you go. Push, PR and Jira comment come only after the report is confirmed (Step 8).
- **Jira status follows automatically** (no extra question): start or resume → `JIRA assign <KEY>` (if unassigned; someone else's → ask) + `JIRA move <KEY> "In Progress"`; report confirmed → comment + `JIRA move <KEY> "Dev Completed"`. Later statuses come from releases and `jira-test`. A move fails → show the statuses the error lists and ask. Never move a ticket backwards without asking.
- Never merge, never force-push, never push to the base branch or `main`.
- Follow the `AGENTS.md`/`CLAUDE.md` of every app the ticket touches, and use the project's stack skills and shared code.
- Commits: `<type>(<module>): <what, lower case>` with footer `Refs: <KEY>`.

## Step 0 · Preconditions

1. `JIRA check` (fails → "run `/jira-setup`", stop). `git status` clean (if not, ask). `gh auth status` (if not, ask them to run `! gh auth login`).
2. UI ticket, or one with a `Design:` line → run the **Figma access check** in `figma-setup`.
3. The local stack runs (the database is reachable; the dev URL from Project facts responds). If not, point to `/repo-setup`.

## Step 1 · Choose the ticket

Key given → use it. No key → `JIRA mine`, propose the top **To Do** ticket: "Work on <KEY> <title>?"

## Step 2 · New or resume?

`git fetch`, then look for a branch starting with `<KEY>-`.
- **Exists** → check it out and run the resume handshake (`herdr-protocol` §6) on `docs/task-plans/<KEY>/`. Show owner, done steps, the **next step** and open questions. Jira assignee isn't the current user → warn and ask. "Continue from step N?" → yes → In Progress → Step 6.
- **Doesn't exist** → Step 3.

## Step 3 · Analyse

Spawn `ticket-analyst` with the ticket key: "full brief and every question, don't guess" → `docs/task-plans/<KEY>/brief.md`. Read it until you could answer Dev's and QA's questions; if it's thin, send it back with `hc send`. Show the user: kind + scope in one line, dependencies that aren't Done, and the questions you can't answer from the sources. Record the answers under **Decisions**.

| Kind | Commit type | Branch |
|---|---|---|
| Bug | `fix` | `<KEY>-fix-<short>` |
| New feature | `feat` | `<KEY>-<short>` |
| Change to an existing feature | `feat` (`fix` if it corrects behaviour) | `<KEY>-<short>` |
| Chore / tech task | `refactor` / `chore` / `docs` / `test` | `<KEY>-<short>` |

## Step 4 · Plan

One line per step, each naming the app:
- **Bug:** a failing test that reproduces it → fix at the root cause → the test passes, plus related tests.
- **New feature:** schema/API → contract (regenerate the client if the project does that) → screen → one test per Expected Behaviour line.
- **Change:** update the code + the tests whose expectation changed (say which) + new tests for the new behaviour.
- **Chore:** the change + proof nothing else moved (same tests green, contract unchanged).

Test titles start with `<KEY>`; e2e tests are tagged `@regression` (see `jira-test`).

Model for the developer, cheapest that fits (from the `developer` chain in `roles.json`):

| Model tier | Pick when |
|---|---|
| light (e.g. Haiku) | ≤ ~3 files; no auth, permission, money or schema change |
| standard (e.g. Sonnet) | normal feature/bug: form + validation + API + tests, small schema change |
| heavy (e.g. Opus) | money, permissions, security, tenant isolation, data migrations, many modules |

## Step 5 · Start

Show kind + plan + model; ask "OK to start?" Then: create the branch from the latest base branch, create `PROGRESS.md` from the template, and update Jira (Hard rules) with one line to the user.

## Step 6 · Build (loop per plan step)

1. Spawn `developer` (`dev-<KEY>`) with a brief for this step (the 7 items per `herdr-protocol` §2; follow `incremental-implementation`). Answer questions with `hc send`.
2. Review its diff (match plan and project rules), tick the step, set **Next**, commit locally (`refactor`/`feat`/`fix`).
3. Spawn `reviewer` (`reviewer-<KEY>`) on the diff (`code-review-and-quality` + `code-simplification`) before moving on. Defects → back to the developer.

## Step 7 · QA

Spawn `qa` (`qa-<KEY>`): verify against Expected Behaviour lines in `brief.md`, run the regression suite (the developer runs the check commands), and verify UI using `verify-ui` → `qa-report.md`. Defects → Step 6 loop → re-test. Never report green without QA's run.

## Step 8 · Report, then wait

Save as `docs/task-plans/<KEY>/report.md` (see [story-format.md](../../references/story-format.md) for expected behaviour standards) and show it:

```
## <KEY> · <title>   (<kind>, branch <KEY>-…, N commits, not pushed)
**Asked:** 1–2 lines from the ticket.
**Cause** (bugs): what was wrong and why.
**Done:** - <file>: <what changed and why>
**Code:** key hunks of `git diff origin/<base>...HEAD`.
**Tests:** added/updated (names) · results (command → pass/fail).
**API contract:** unchanged / additive / breaking (+ what).
**Design differences:** Figma vs built, and why (or "matches design").
**How to check it:** URL, login, clicks, expected result.
**Open points / risks:** …
**Proposed PR:** `<type>(<module>): <title> (<KEY>)` + body.
**Proposed Jira comment:** Dev completed · branch · PR link · Summary.
```

Ask: **"Push this branch, create the PR, post this comment and move <KEY> to Dev Completed?"** Changes requested → Step 6, then report again.

## Step 9 · Push, PR, Jira (only after yes)

Follow `git-workflow-and-versioning` (+ `sync-branch`):
1. `git push -u origin <branch>`.
2. `gh pr create --base <base> --title "…" --body-file docs/task-plans/<KEY>/pr.md` → show the link.
3. Post comment and transition Jira: `JIRA comment <KEY> --file …` → `JIRA move <KEY> "Dev Completed"`.
4. `PROGRESS.md` → `Status: Dev completed`; commit locally.
5. Reply: PR link, Jira status, comment as posted.

## Pausing

User stops mid-way → make **Next** and **Open questions** current and commit locally. Ask whether to push so a teammate can resume (only a pushed branch can be resumed). Offer a Jira comment: "Paused at step N/M on <branch>. Next: …". The status stays In Progress.

Output style: short; tables and bullets. Full text only for the report and anything the user must approve.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "Herdr is offline or failing, so Lead will just write the code and skip dispatching workers" | Forbidden (Silent Role Substitution). If `hc` fails, stop and tell the user to start Herdr; do not silently absorb worker roles. |
| "The user gave me the Jira ticket, so I can start coding without confirming the plan" | Forbidden. Analysis and plan must be shared before bulk implementation begins. |
| "Tests take too long or were run in an earlier step, so I will mark checks passed" | Forbidden. The developer runs the project check commands and ticket tests; record real output. |
| "I'll push the branch and comment on Jira before the user reviews the report" | Enforced by permissions (T-07); a refusal means stop, not work around. Push, PR, and Jira transitions require explicit user confirmation in Step 8. |

## Red Flags

- Starting code implementation before presenting the ticket analysis and plan
- Taking over developer or reviewer work in the Lead session when Herdr dispatch errors occur
- Claiming tests or checks passed without output evidence in `report.md`
- Pushing to origin, creating PRs, or updating Jira status to Dev Completed before user confirmation in Step 8

## Verification

Before concluding ticket work, confirm:

- [ ] Plan and brief were established before starting implementation
- [ ] Workers were dispatched through Herdr; if Herdr was offline, execution stopped and alerted the user
- [ ] Check commands and ticket tests were executed and outputs recorded in `report.md`
- [ ] Branch push, PR creation, and Jira transition were only performed after explicit user sign-off in Step 8

