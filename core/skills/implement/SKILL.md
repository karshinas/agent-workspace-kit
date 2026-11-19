---
name: implement
description: Single-agent implementation workflow for a small, well-understood change — reads project rules and the design reference, inspects affected code, checks git state, plans, implements, runs checks, and logs the work. Use for a fix or small feature that one agent can finish in one session. For multi-ticket or multi-layer work use `design-driven-development`; for a Jira ticket use `jira-work`.
---

# Implement

Follow in order. Project values come from `AGENTS.md` → **Project facts**.

1. **Rules.** Read `AGENTS.md` plus the `CLAUDE.md`/`AGENTS.md` of every app you touch, and load the stack skills (`<stack>-rules`, `<stack>-new-module`) if the project has them.
2. **Design reference.** UI change → open the screen in the design reference and say what it specifies before coding. Screen missing or ambiguous → describe the closest match and ask; don't guess.
3. **Inspect.** Read every file the change touches and list everything it must reach: callers, tests, fixtures, config, exports.
4. **Git state.** `git status`; stash uncommitted work (`git stash push -u -m "before-<task>"`). Note the branch.
5. **Plan** (in chat, not a file): files to change, migrations (yes/no), checks to run, expected design deviations. Wait for the user only if it involves a migration on a shared DB, a schema change or a breaking API change.
6. **Implement.** Follow the repo's conventions; reuse existing components, helpers and patterns. New logic → a test first (`test-driven-development`).
7. **Checks.** Run the project's check commands for each app you touched. Report each as passed / failed / not run (with the reason).
8. **Log.** Append a run-log entry to `docs/task-plans/<task>/PROGRESS.md` (create it if missing): request, design reference, files changed, migrations, checks, design deviations, open questions.

Never claim a screenshot, comparison or check ran unless the tool actually ran it.
