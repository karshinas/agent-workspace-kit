---
name: review-driven-optimization
description: Audits, simplifies and optimizes an existing module or submodule. Mode 1 is a report-only audit by a single agent with no code changes. Mode 2 is a multi-agent audit and behaviour-preserving refactor with Herdr reviewer workers. Use for "review the <module> module", "clean up / optimize <module>", "audit <module> before release", "what's wrong with <module>".
---

# Review-Driven Optimization

Project values come from `AGENTS.md` → Project facts. Everything lives in `docs/reviews/<target>/`.

Choose the mode:
- **Mode 1 (Report-only audit):** single agent, read-only, audits files against the four pillars, writes `module-review.md`.
- **Mode 2 (Audit & Refactor):** loads `herdr-protocol` (dispatch, briefs, handoffs, failover), Tech Lead partitions into slices, Herdr workers audit $\rightarrow$ user approval gate $\rightarrow$ refactor with checks.

---

## The Four Pillars (Both Modes)

Evaluate each file against:
1. **Rule book:** the project's `AGENTS.md`/`CLAUDE.md` rules and stack skills (`<stack>-rules`). Quote the rule a finding breaks.
2. **Quality & correctness** (`code-review-and-quality`): spec match, edge cases, loading/empty/error states, client and server validation agree, no unsafe `any`, tenant/permission scoping.
3. **Simplification** (`code-simplification`): nesting of 4+ levels → guard clauses; components over ~300 lines → split; dead code; needless abstraction. Behaviour must stay identical.
4. **Performance** (`performance-optimization`): unstable props/callbacks causing re-renders, awaits inside loops (N+1), unbounded list queries, heavy code not lazy-loaded.

One line per finding: `[critical|major|minor] file:line — pillar — problem → fix (est. lines saved)`.

---

## Mode 1 · Report-Only Audit (Single Agent)

1. **Collect files:** Run `python3 .agents/skills/codebase-map/scripts/map_workspace.py . --module <target>`. Trace imports if needed (see `codebase-map` Deep Module Inventory).
2. **Audit:** Inspect every file against the four pillars.
3. **Report:** Write `docs/reviews/<target>/module-review.md` (summary, findings by pillar, numbered fix plan, unmatched API calls). Show summary in chat and stop. Make no code changes.

---

## Mode 2 · Audit & Refactor (Multi-Agent)

Load `herdr-protocol`.

### Phase 1 · Audit (no source changes)
1. **Map:** run `python3 .agents/skills/codebase-map/scripts/map_workspace.py . --module <target>` → `00-inventory.md`.
2. **Branch:** `git-sync` creates `refactor/<target>` from the base branch (`sync-branch`).
3. **Slice:** group files into review slices (3–5 related files per slice, dedicated slice for files >300 lines). Write `brief-slice-NN.md`.
4. **Dispatch:** one `reviewer` worker per slice via Herdr CLI.
5. **Consolidate:** merge slice findings into `consolidated-audit-plan.md`.
6. ⛔ **Upfront Plan Approval Gate (HARD STOP):** Follow the approval gate protocol in `pm` §1 Step 3. No source edits until the user approves.

### Phase 2 · Refactor (approved steps only)
1. Re-dispatch slice workers with only their approved steps. Behaviour preserved (`incremental-implementation`). Tests first where coverage is missing (`test-driven-development`).
2. After each slice: Tech Lead reads diff and the developer's check output, commits locally (`refactor(<scope>): <what>`).
3. **Gate:** all checks green, no broken API contracts, approved steps verified.
4. **Report:** lines removed, nesting depth before → after, findings fixed/deferred, check results. Follow `git-workflow-and-versioning` for PR.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The findings are obvious, so I can start refactoring before user approval" | Forbidden. Upfront plan approval (`pm` §1 Step 3) is a mandatory HARD STOP before Phase 2 refactoring. |
| "The Herdr daemon is stopped, so I'll audit all slices in the coordinator session" | Forbidden (Silent Role Substitution). If `hc` fails, notify user to run `herdr` or `hc server start`. |
| "Refactoring was trivial so checks don't need to run" | Forbidden. Check commands must pass after each slice. |
| "I'll push the branch or wait with `hc wait`" | Enforced by permissions (T-07); a refusal means stop, not work around. |

## Red Flags

- Modifying code during Mode 1 or Phase 1
- Skipping the upfront user approval gate before refactoring
- Disregarding the four pillars or inventing unwritten rules
- Silently executing worker roles when Herdr commands fail

## Verification

Before declaring review or refactor complete, confirm:

- [ ] All files were audited strictly against the four pillars
- [ ] For Mode 1: `module-review.md` written, no source files modified
- [ ] For Mode 2: User approval secured before Phase 2 began; all checks green after refactoring
- [ ] Active supervision (`agentkit watch`) used throughout

