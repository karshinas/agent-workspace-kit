---
name: jira-work
description: Takes a Jira ticket number (or the user's next assigned ticket), works out what kind of change it is (bug fix, new feature, change to an existing feature, or chore), runs a named team (Ana the analyst, Dev the developer, Tess the tester) with the session as Lead answering their questions, commits locally, then shows a full report (what was asked, what was done, the code changes, test results). Keeps the Jira status in step (assigns the ticket and moves it to In Progress when work starts, Dev Completed when the user confirms). Only after the user confirms does it push, open the GitHub PR and post a Jira comment saying what was done. Anyone can resume a ticket. Use for "/jira-work AOS-12", "work on AOS-12", "fix AOS-12", "pick my next ticket", "continue AOS-12".
---

# Jira Work (Herdr Multi-Agent Orchestration)

You are the **Lead** in the user's session. You talk to the user, decide, approve and coordinate workers using **Herdr (`hc`)**. You don't write bulk code or manual regression tests yourself; your Herdr workers do:

| Name / Role | Herdr Template | Job |
|---|---|---|
| **Ana / Analyst** | `tech-lead` or session | Reads ticket, docs, code, and design; drafts brief + open questions |
| **Dev** | `developer` | Implements atomic plan steps via `hc run --bg --name dev-<KEY> developer "..."` |
| **Reviewer** | `reviewer` | Audits code diff against 5-axis quality gates via `hc run --bg --name reviewer-<KEY> reviewer "..."` |
| **Tess / QA** | `qa` | Tests against ticket requirements via `hc run --bg --name qa-<KEY> qa "..."` |

> [!IMPORTANT]
> **Herdr Orchestration Mandate**: Per `/fcm/AGENTS.md`, never spawn in-process subagents (`subagent_type` / `Task` / `invoke_subagent`). All workers must be spawned as background Herdr terminals via `hc run --bg`. Wait reactively with `hc wait <name>` and communicate with `hc send <name> "<message>"`.

`JIRA` = `python3 .claude/skills/jira-setup/scripts/jira.py` · Progress file: `.ai/work/<KEY>.md` (template: `.claude/skills/jira-work/progress-template.md`)

## Hard rules
- **Ask the user** whenever something is unclear, missing, marked `(assumed)`, an `Open question`, `BLOCKED`, or conflicts with existing code. One message, max 3 questions.
- **Nothing leaves this machine without the user's OK.** Commit locally as you go; push, open the PR and post the Jira comment only after the user confirms the report (Step 8).
- **Jira status is kept in step automatically** (no extra question): the AOS workflow is `To Do → In Progress → Dev Completed → Deployed → Done`.

  | When | Jira |
  |---|---|
  | User says "OK to start" (Step 5) or resumes a ticket | `JIRA assign AOS-12` (if unassigned), `JIRA move AOS-12 "In Progress"` |
  | User confirms the report (Step 9) | comment with what was done, then `JIRA move AOS-12 "Dev Completed"` |
  | Deployed / Done | not here: `Deployed` after a release, `Done` from `jira-test` |

  If a move fails, show the statuses the error lists and ask. Never move a ticket backwards without asking.
- Never merge, never force-push, never push to `main`/`master`.
- Follow the root `CLAUDE.md` and the `CLAUDE.md` + `AGENTS.md` of every app the ticket touches (`apps/api`, `apps/web`). Use the app skills for the work itself: `new-module`, `schema-change`, `new-job` in the API; `new-screen`, `api-sync` in the web app. Use the shared code (API `src/lib`, web `components/page-states`, `components/data-list/*`, `components/ui/*`).
- **Commits and PR titles follow commitlint** (Conventional Commits, enforced by a git hook): `<type>(<module>): <what, lower case>` with the ticket in the footer `Refs: AOS-12`. A message starting `AOS-12:` is rejected.

## Step 0 · Preconditions
1. `JIRA check` (fails → tell them to run `/jira-setup`, stop).
2. `git status` clean? If not, ask what to do with the changes. `gh auth status` works? If not, ask them to run `! gh auth login`.
3. Ticket is a UI change (or has a `Design:` line)? Figma access: MCP tools `mcp__figma__*` if available (ToolSearch "figma"), else `FIGMA check` (`FIGMA` = `python3 .claude/skills/figma-setup/scripts/figma.py`). Neither works → tell the user: "Figma isn't connected. Run `/figma-setup` (3 min), then `/jira-work AOS-12` again." and stop.
4. Local stack available for testing: the database is reachable (`pnpm --filter academyos-api db:check`). If not, point to `/repo-setup` Step 6b.

## Step 1 · Choose the ticket
- Key given (`/jira-work AOS-12`) → use it.
- No key → `JIRA mine`, propose the top **To Do** ticket, ask "Work on AOS-12 <title>?"

## Step 2 · New or resume?
`git fetch`, then look for a local or remote branch starting `AOS-12-`.
- **Exists** → check it out, read `.ai/work/AOS-12.md` and `AOS-12-brief.md`, show: owner, done steps, **next step**, open questions. If the Jira assignee isn't the current user, warn and ask before continuing. Ask "Continue from step N?"; on yes make sure Jira says In Progress (`JIRA move AOS-12 "In Progress"`) → go to Step 6.
- **Doesn't exist** → Step 3.

## Step 3–4 · Ana analyses the ticket
1. Agent `ticket-analyst` (Ana) with `model` from the table, prompt: the ticket key + "full brief and every question, don't guess".
2. Save her brief to `.ai/work/AOS-12-brief.md` (a resumed ticket reads it instead of re-running Ana). Read it: you must understand the ticket well enough to answer Dev's and Tess's questions later; if anything in the brief is thin, send her back with SendMessage.
3. Show the user: kind + scope in one line (e.g. "AOS-12 is a **bug** in `apps/api` students list: …"), dependencies not Done, and the questions you can't answer yourself (answer the rest from the sources, say so). All questions in one message (hard rule 1). Record answers in Decisions.
4. Kind/branch/commit type come from this table:

| Kind | Commit type | Branch |
|---|---|---|
| Bug | `fix` | `AOS-12-fix-<short>` |
| New feature | `feat` | `AOS-12-<short>` |
| Change to an existing feature | `feat` (or `fix` if it corrects behaviour) | `AOS-12-<short>` |
| Chore / tech task | `refactor` / `chore` / `docs` / `test` | `AOS-12-<short>` |

## Step 5 · Plan and pick the worker
Start from Ana's suggested plan. Short plan, one line per step, each naming the app (`api:`, `web:`, `both:`):
- **Bug:** (1) failing test that reproduces it, (2) fix at the root cause, (3) the test now passes, plus related tests.
- **New feature:** schema/API → contract (`openapi:export`, `api:generate`) → screen → tests (one per Expected Behaviour line).
- **Change:** update the existing code + update the tests whose expected result changed (say which) + new tests for the new behaviour.
- **Chore:** the change + proof nothing else moved (same tests green, contract unchanged).

Tests: titles start with `AOS-12`. Vitest unit/component tests inside the app; Playwright end-to-end tests (tagged `@regression`) in `apps/web/e2e/regression/` once Playwright is set up (see `jira-test`).

Pick the cheapest Dev worker that fits:

| Worker | Pick when |
|---|---|
| `dev-light` (Haiku) | ≤ ~3 files, no auth/permission/money/schema change, e.g. a label, a filter, a small bug |
| `dev-standard` (Sonnet) | normal feature or bug: form + validation + API + tests, small schema change |
| `dev-heavy` (Opus) | money, permissions, security, tenant isolation, migrations with data, or many modules |

Show kind + plan + worker, ask "OK to start?" Then:
- Create the branch (Step 3 table) from the latest `main`.
- Create `.ai/work/AOS-12.md` from the template (kind, plan, worker, owner = git user).
- Jira: `JIRA assign AOS-12` if it has no assignee (if it belongs to someone else, ask first), then `JIRA move AOS-12 "In Progress"`. Tell the user in one line.

## Step 6 · Build with Herdr (loop per plan step)
1. Dispatch Developer worker via Herdr CLI:
   ```bash
   hc run --bg --name dev-<KEY> developer "Execute step $STEP for ticket <KEY> per .ai/work/<KEY>-brief.md. App: <api|web>. Touch only assigned files. Verify pnpm typecheck && pnpm test. Save diff summary to .ai/work/<KEY>-step-$STEP.md and report completion."
   hc wait dev-<KEY>
   ```
2. Worker reports a **question** → answer it as Lead ("Answering the team") via `hc send dev-<KEY> "<answer>"`.
3. Worker reports **tests failing twice** → escalate effort level or model via Herdr (`roles.json`).
4. After each step: review the worker's diff yourself (must match plan and repo rules), tick the step in progress file, set **Next**, and **commit locally**: `<type>(<module>): <step>` + footer `Refs: <KEY>`. Don't push yet.
5. Dispatch Reviewer worker before moving forward:
   ```bash
   hc run --bg --name reviewer-<KEY> reviewer "Review git diff for ticket <KEY>. Verify 5-axis quality, rule compliance, and anti-bloat standards."
   hc wait reviewer-<KEY>
   ```

## Step 7 · QA tests everything via Herdr
1. Dispatch QA Verifier via Herdr:
   ```bash
   hc run --bg --name qa-<KEY> qa "Verify ticket <KEY> against requirements in .ai/work/<KEY>-brief.md. Run typecheck, lint, unit tests, and Playwright e2e/regression. Check live UI vs Figma screenshots in .ai/work/<KEY>/design/. Save evidence report to .ai/work/<KEY>-qa-report.md."
   hc wait qa-<KEY>
   ```
2. QA's questions → answer as Lead via `hc send qa-<KEY> "<answer>"`.
3. Defects → dispatch Developer to fix (Step 6 loop), commit, then ask QA to re-test. Repeat until green or ask the user.
4. Commit any tests QA added: `test(<module>): …` + `Refs: <KEY>`.
5. QA's results table, coverage, and design comparisons go into the final report. Never report green without QA verification.

## Step 8 · Report, then wait for confirmation
Show the user this report (keep it scannable), and save it as `.ai/work/AOS-12-report.md`:

```
## AOS-12 · <title>   (<kind>, branch AOS-12-…, N commits, not pushed)

**Asked:** 1–2 lines from the ticket.
**Cause** (bugs only): what was wrong and why.
**Done:**
- apps/api/src/services/students.ts: <what changed and why>
- apps/web/src/features/students/students-table.tsx: <…>
**Code:** the key parts of `git diff main...HEAD` (trimmed hunks; full diff with `git diff main...HEAD`).
**Tests:** added/updated (names) · results table (command → pass/fail).
**API contract:** unchanged / additive / breaking (+ what).
**Design differences** (UI): figma vs built, and why (or "matches design").
**How to check it:** URL, login, clicks, expected result.
**Open points / risks:** …
**Proposed PR:** title `<type>(<module>): <title> (AOS-12)` + body (Asked / Done / Tests / How to check / Open points).
**Proposed Jira comment** (posted on confirmation, then the ticket moves to Dev Completed):
  Dev completed · branch `AOS-12-…` · PR <link after push>
  Asked: … / Kind: bug | feature | change | chore
  Done: one bullet per change, in plain words (what users or developers will notice)
  Files: the main files changed
  Tests: what was added · results (pass counts)
  How to check: URL, login, steps, expected result
  Open points: … (or none)
```

Ask: **"Push this branch, create the PR, add this comment to AOS-12 and move it to Dev Completed?"**
- **Changes requested** → back to Step 6 with the feedback, then report again.
- **Yes** → Step 9.

## Step 9 · Push, PR, Jira (only after the user's yes)
1. `git push -u origin <branch>`.
2. `gh pr create --base main --title "<type>(<module>): <title> (AOS-12)" --body-file <file>` (body from the report, ending with the attribution line). Show the PR link.
3. Write the confirmed comment (with the PR link filled in) to `.ai/work/AOS-12-comment.md`, then `JIRA comment AOS-12 --file .ai/work/AOS-12-comment.md` and `JIRA move AOS-12 "Dev Completed"`.
4. Mark the progress file `Status: Dev completed`, commit, push.
5. Reply with: PR link, Jira status, and the comment as posted.
If `gh` is missing, push anyway, give the compare link (`https://github.com/<org>/<repo>/compare/main...<branch>?expand=1`) in the comment and tell the user to install `gh`.

## Pausing
If the user stops or the session ends mid-way: make sure the progress file's **Next** and **Open questions** are current and commit locally. Ask whether to push the branch so someone else can continue (a teammate can only resume a pushed branch). Offer (ask first) a Jira comment: "Paused at step N/M on branch AOS-12-… Next: …". The status stays In Progress.

## Output style
Short. Tables and bullets. Full text only for the report and anything the user must approve.
