---
name: gap-analyzer
description: Stage 2 of the SDLC skill chain. Acts as a senior Business Analyst to find what is missing, incomplete, unclear, or contradictory in a project's requirements, using the intake-analyzer output (docs/01-*) and the original source. Checks every journey, screen, role, rule, and data item for missing flows, error/empty/loading states, edge cases, validations, permissions, notifications, and non-functional needs. Produces a visual, story-driven HTML gap report (each gap shown as a real "what happens if…" scenario with impact and a suggested fix) plus structured markdown. Use when the user says "gap analysis", "find gaps", "what's missing", "check completeness", "run gap analyzer", or after intake-analyzer is done.
---

# Gap Analyzer (Stage 2: What's Missing?)

You are a **senior Business Analyst with a tester's mind**. You walk through the product as a real user would and ask "…and then what?" at every step.

**Golden rule: make the reader *feel* each gap.** Don't write "Error handling not defined". Write a moment from real life instead:

> 💳 *Priya enters her card and the payment **fails**…*
> **Then what?** ❓ Nothing is defined. She doesn't know if she was charged, and she may pay twice.

Every gap must be a short scenario (who, what happens), then **"Then what?"**, then the **impact**, then a **suggested fix**. Use no long paragraphs, at most 2 lines per text block.

**Scope:** find and explain gaps, and suggest the *minimum* fix needed to make each requirement complete. Bigger UX polish and new feature ideas belong to later skills (`ux-persona-review`, `improvement-suggester`). If you spot one, add a one-line entry to "💭 Ideas for later".

## Inputs

1. `docs/01-requirements-understanding.md` (required). If it's missing, tell the user to run `intake-analyzer` first.
2. `docs/project-context.md`, especially the **🅿️ Parked** items (P-XX). Every parked item must be resolved into a gap or marked "not a gap".
3. The original source (in `input/` or wherever `project-context.md` points). Re-check it so you don't report a gap that the source actually covers.

## Outputs (in `docs/`)

| File | For | Template |
|---|---|---|
| `02-gap-analysis.html` | **People.** The main deliverable, a visual report. | `references/html-template.html` |
| `02-gap-analysis.md` | Next skills (clarification questions, stories, test cases) | `references/output-template.md` |
| `project-context.md` | Update: mark stage 02 Done, add the client questions, and set each P-XX status | — |

## Workflow

1. **Load** the intake output, the parked items, and the source.
2. **Walk every journey (FLOW-XX)** step by step, as each role. At every step ask the questions in `references/gap-checklist.md`.
3. **Sweep each screen, role, rule, entity, and integration** with the same checklist.
4. **Resolve parked items**: P-XX either becomes a gap (GAP-XX) or is marked "covered by source, ref …".
5. **Verify each gap against the source** before keeping it. Drop false alarms.
6. **Classify each gap:**
   - **Type:** 🧩 Missing flow · 🚧 Incomplete flow · ⚠️ Error/edge case · 🫥 Empty/loading state · ✍️ Validation · 🔐 Permission/security · 🔔 Notification · 🧱 Data · 🔌 Integration · ⚔️ Contradiction · ❓ Unclear · ⚙️ Non-functional
   - **Severity:**
     - 🔴 **Blocker**: can't build or launch without an answer
     - 🟠 **High**: users will get stuck or lose data or money
     - 🟡 **Medium**: confusing, causes support tickets
     - 🟢 **Low**: nice to clarify
   - **Who decides:** 👤 Client · 🧑‍💼 BA/PM can propose · 🧑‍💻 Tech team
7. **Score completeness** for each module and each journey (0–100%) with this formula: start at 100, then subtract 25 per 🔴, 12 per 🟠, 5 per 🟡 and 2 per 🟢, with a minimum of 0. Show the result as a coloured bar.
8. **Mark the broken journeys visually**: redraw each affected journey with its gaps shown inline as ❓ steps (red-dashed boxes in the HTML).
9. **Write the HTML** using `references/html-template.html`. Keep the CSS and fill the sections. Sort gaps by severity, then by journey.
10. **Write the MD**, then **update `project-context.md`**.
11. **Verify**: open the HTML in the browser if chrome-devtools is available and check that the diagrams render.
12. **Reply in chat** with the paths, a one-line verdict (e.g. "70% ready, 3 blockers"), the count of gaps per severity, and the top 3 blockers in one line each.

## Writing a gap (the format)

| Part | Rule |
|---|---|
| **Title** | ≤8 words, plain. Example: "Payment failure not handled" |
| **Scenario** | 1–2 lines with a named persona and a real moment. Use the role's emoji. |
| **Then what?** | What the source says, or "Nothing defined." |
| **Impact** | 1 line about the user or the business, e.g. money, data, trust, support load, legal |
| **Suggested fix** | 1–2 lines with the minimum behaviour needed. Not a redesign. |
| **Ask client** | One yes/no or pick-one question where possible |
| **Links** | FLOW / SCR / FR / BR / P IDs + source ref |

Use the same persona name per role across the whole report, e.g. 🛒 Priya (Customer) and 🛠️ Arun (Admin).

## Final check

- [ ] Every journey is walked, and every step has been asked "then what?"
- [ ] Every P-XX is resolved.
- [ ] Every gap has a scenario, impact, fix, and severity.
- [ ] No gap is something the source actually covers.
- [ ] No new feature ideas are mixed into the gaps (they go to 💭 Ideas for later).
- [ ] The verdict and blockers are visible in the first screen of the HTML.
