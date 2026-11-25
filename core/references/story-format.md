# Story Format (House Standard)

Shared specification for user stories and Jira tickets. Used by `user-stories`, `jira-work`, `jira-test`, and `multi-agent-feature-development`.

## Description Body Format

```
Description
Currently, <what the user can't do / the problem>.

Business Requirement
<what the system should allow, one or two lines>
Role: <role> · Screen: <SCR-xx name>

Fields
- <Field>* (<rule>)        ← * = required; omit section if no form

Expected Behaviour
- <precise, testable rule: input/action → result>
- <limits, validation, errors, notifications, audit>
- Only data of the admin's own academy is shown or changed (tenant isolation).
- Branch picker appears only when the academy has 2+ branches (CR-25, BR-44).

Out of scope
- <what this ticket does not cover>   ← optional

Design: <Figma frame link> (<frame name>)   ← required for UI tickets; several lines for several states

Source: <FR/BR/CR/SCR/AD ids>
Depends on: <ticket or story id>            ← optional
Open question: <Q-xx / GAP-xx>              ← optional
```

## Formatting Rules
- Lines starting `- ` become bullets in Jira; other lines become paragraphs.
- Title: verb first, short (e.g. "Add branch", "Reject make-up request").
- Bugs: Description = steps to reproduce, Expected vs Actual.
- Precise enough for an AI to build and test: exact fields, limits, error texts, which screen, what is out of scope.
- Priority: Highest (first slice / blocks others) · High (core setup) · Medium (daily operations) · Low (later).
