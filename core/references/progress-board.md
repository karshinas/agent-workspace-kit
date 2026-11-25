# Progress Board Standard (`PROGRESS.md`)

The live state board for multi-step tasks and workflows (`multi-agent-feature-development`, `jira-work`, `review-driven-optimization`).

## File Location
`docs/task-plans/<task-or-ticket>/PROGRESS.md`

## Structure
```markdown
# Progress — <task-name>
Branch: <branch> · Snapshot: <sha> · Status: NOT-STARTED | IN-PROGRESS | BLOCKED | COMPLETE

| ID | Title | Layer | Depends | Phase | Status | Done |
|---|---|---|---|---|---|---|
| T-01 | <title> | <Backend/Frontend/Config> | — | 1 <Phase> | DONE | [x] |
| T-02 | <title> | <layer> | T-01 | 1 <Phase> | IN-PROGRESS | [ ] |

## Next
<Next concrete action>

## Open questions
- <Question or decided item>

## Run log
- <YYYY-MM-DD> <Engine>: <What was done>. Checks: <passed/failed/not run>.
  **Notes for next agent:** <mandatory guidance for the next turn or teammate>
```

## Rules
- Only the coordinator (Tech Lead / Lead) updates `PROGRESS.md`.
- Tick each checkbox as soon as it is verified, never batch at the end.
- Locked tickets: after upfront "go" gate approval, ticket scope is locked; scope additions require user approval.
- Every run-log entry MUST conclude with **Notes for next agent**.
