---
name: review-driven-optimization
description: Audits, simplifies and optimizes an existing module or submodule with Herdr reviewer workers. Tech Lead maps the module (module-codebase-inventory), partitions files into review slices, workers audit each slice against four pillars (project rule book, quality/correctness, simplification, performance), Tech Lead consolidates one audit plan → HARD STOP for user approval → workers refactor with behaviour preserved → checks → report. Use for "review the <module> module", "clean up / optimize <module>", "audit <module> before release".
---

# Review-Driven Optimization

Load `herdr-protocol` (dispatch, briefs, handoffs, failover). Project values come from `AGENTS.md` → Project facts. Everything lives in `docs/reviews/<target>/`.

## Phase 1 · Audit (no source changes)

1. **Map:** run `module-codebase-inventory` on `<target>` → `00-inventory.md`.
2. **Branch:** `git-sync` creates `refactor/<target>` from the base branch (`sync-branch`).
3. **Slice:** group files into review slices:
   - 3–5 related files per slice (route pages; a component and its modals and utils; backend routes and schemas),
   - a dedicated slice for any file over ~300 lines.
   Write `brief-slice-NN.md` per slice (the 7 brief items; scope = its file list).
4. **Dispatch** one `reviewer` per slice: `hc run --bg --name reviewer-<target>-NN reviewer "Audit the files in docs/reviews/<target>/brief-slice-NN.md with the four pillars of review-driven-optimization. Write review-slice-NN.md. No source edits."`
5. **The four pillars** (each worker, each file):
   1. **Rule book:** the project's `AGENTS.md`/`CLAUDE.md` rules and stack skills (`<stack>-rules`). Quote the rule a finding breaks.
   2. **Quality & correctness** (`code-review-and-quality`): spec match, edge cases, loading/empty/error states, client and server validation agree, no unsafe `any`, tenant/permission scoping.
   3. **Simplification** (`code-simplification`): nesting of 4+ levels → guard clauses; components over ~300 lines → split; dead code; needless abstraction. Behaviour must stay identical.
   4. **Performance** (`performance-optimization`): unstable props/callbacks causing re-renders, awaits inside loops (N+1), unbounded list queries, heavy code not lazy-loaded.
   One line per finding: `[critical|major|minor] file:line — pillar — problem → fix (est. lines saved)`.
6. **Consolidate** into `consolidated-audit-plan.md`: rule-book compliance, top simplifications (with size and nesting before → after), performance risks, numbered remediation steps grouped by slice, and risk per step.
7. ⛔ **PM presents the plan and stops.** No source edits until the user approves (they may approve only some steps).

## Phase 2 · Refactor (approved steps only)

1. Re-dispatch the slice workers with only their approved steps. Behaviour preserved: same inputs, outputs and side effects. Tests first where coverage is missing (`test-driven-development`).
2. After each slice: the Tech Lead reads the diff, runs the project's check commands, then commits locally (`refactor(<scope>): <what>`).
3. **Gate:** all checks green in every app touched, no broken API contracts, every approved step done or explicitly deferred.
4. **Report:** lines removed, nesting depth before → after, findings fixed / deferred, check results. Ask before pushing or opening the PR.
