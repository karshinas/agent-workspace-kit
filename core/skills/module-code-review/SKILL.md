---
name: module-code-review
description: Report-only code review of one module or submodule (e.g. billing, people/members) by a single agent, with no workers and no code changes. Finds the module's files with the codebase map, audits each against the four pillars (project rule book, quality/correctness, simplification, performance) and writes one prioritized findings report with a fix plan. Use for "/module-code-review <module>", "review the <module> code", "what's wrong with <module>". To also fix the findings with a team, hand off to review-driven-optimization.
---

# Module Code Review (report only)

One agent, read-only. Project values come from `AGENTS.md` → Project facts. Output: `docs/reviews/<module>/module-review.md`.

## 1. Collect the files

```bash
python3 .agents/skills/codebase-map/scripts/map_workspace.py . --module <module>
```

If the module is large, or the map misses children, run `module-codebase-inventory` too. Read every file in the list; skip shared UI and library code.

## 2. Audit

Apply the **four pillars** exactly as defined in `review-driven-optimization` → Phase 1, step 5: rule book, quality & correctness, simplification, performance. Write one line per finding:

`[critical|major|minor] file:line: pillar: problem → fix (est. lines saved)`

Only report what you read in the code. Mark guesses as *inferred*.

## 3. Report

`module-review.md` contains:

- **Summary:** files reviewed, finding counts by severity, and the three most important problems.
- **Findings,** grouped by pillar, critical first.
- **Fix plan:** numbered steps, each with its risk and the files it touches.
- **Unmatched API calls** for this module, from the map: a missing endpoint is a finding.

Show the summary and stop. Change no code. If the user wants the fixes, offer `review-driven-optimization` Phase 2 with this report as the approved plan, or `implement` for one or two small steps.
