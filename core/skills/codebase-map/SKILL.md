---
name: codebase-map
description: The workspace map every agent reads before searching code. docs/codebase-map.md (apps, layout, modules, UI → API → DB links), .json (full index) and .html (Mermaid diagrams for people), written by a deterministic standard-library scanner and kept fresh by git hooks. Use when finding a module's files (pages, components, API clients, backend routes, schemas) without grepping, giving workers code pointers, checking map staleness, or after "map the codebase", "where is X", "refresh the map".
---

# Codebase Map

The scanner does the facts (deterministic, no timestamps, so commits only change when the code's shape does). Judgment (rules, new-module recipes) lives in the Tier 2 skills that `agent-architect` writes from this map.

`MAP` = `python3 .agents/skills/codebase-map/scripts/map_workspace.py .` (run it from the workspace root).

## Files

| File | For | What's in it |
|---|---|---|
| `docs/codebase-map.md` | agents (read first, ~150 lines) | Needs review · Apps (kind, stack, commands) · Conventions · links · layout · modules · API links matched/unmatched · migrations + schemas |
| `docs/codebase-map.json` | agents and scripts | Everything: per-app pages, every backend route (method, path, file), every frontend call → the route file serving it, modules, `conventions` (apps + repos), `needs_review` |
| `docs/codebase-map.html` | people | Same look as the intake reports: app graph, UI → API → DB flowchart per main module, API gaps, data. Open in a browser |
| `docs/codebase-map.config.json` | the team (hand-edited, optional) | Module aliases and ignores; the only map file you edit |

## Use

| Need | Command |
|---|---|
| One module's files by layer (page → component → hook → API client → backend route → schema → test) and which backend route serves each endpoint | `MAP --module <name>` (plural, kebab or camelCase all work) |
| Is the map current? (run at the start of every task; if stale, tell the user and run `MAP`) | `MAP --check` (exit 1 = stale; it lists the stale files) |
| Rename, merge or drop modules | edit `docs/codebase-map.config.json` (`{"aliases": {"old": "module"}, "ignore": ["name"]}`), then `MAP` |
| Leave out stray copies, vendored clones, generated folders | same file: `"exclude": ["path", …]` (not mapped) and `"ignore_repos": [".", "path"]` (git repos to neither read nor hook; `.` = the workspace root). Then `MAP --install-hooks`, which also removes old hooks from those repos |
| Refresh by hand | `MAP` |
| Install the refresh hooks (each teammate, once per clone) | `MAP --install-hooks` |
| Mark "Needs review" handled | `MAP --ack` |

### Deep Module Inventory (`--module` + import tracing)

When planning changes to an existing module, auditing a module, or tracing UI → API → DB for a bug:
1. Run `MAP --module <module>` to get the seed list of files by layer.
2. Follow imports from each page down: components → children (modals, forms, tables) → hooks → API client → backend route → service → DB schema/tables.
3. Write `docs/reviews/<module>/00-inventory.md` (or show in chat):
   - Table: `Layer | File | Lines | Used by / calls | Notes`
   - Highlights: file counts per layer, files >300 lines, and endpoints with no backend match (likely mocks or gaps).


What it covers: every git repo up to 3 levels deep (tracked and untracked but not ignored files, i.e. the current code), plus loose folders. An app is any dir with `package.json`, `pyproject.toml`, `requirements.txt` or `go.mod`. Its kind (frontend, backend, library, workspace) comes from the dependencies. JS/TS, Python (FastAPI, Flask, Django) and Go routes are detected.

## Reading it right

- **Unmatched call** = the frontend calls an endpoint no scanned route serves. Possible causes: the endpoint is missing (a real gap, flag it), an external API, a catch-all handler (e.g. an auth library), or a mock. Check before trusting it either way.
- Routes registered under a prefix are matched by their path suffix, so `/api` prefixes don't matter. A route made only of params (e.g. `/:id`) is attributed to its file's folder name.
- Modules are names that appear in feature folders (`components/<x>`, `routes/<x>`, `app/<x>`, …) and in at least one page, API call, route or schema. UI building blocks (button, dialog) don't count.
- **Conventions** are measured from the code, not guessed. Per app: `naming` (dominant case per extension and for dirs), `tests` (suffix, layout, example; `none` = no tests; `mixed` also covers tests named only by their folder, e.g. `__tests__/x.ts`), `imports` (tsconfig/jsconfig `paths` aliases + dominant internal style), `lint` (tool → nearest config), `modules` (layers at least half the modules have + the richest example). Per repo: `commits` (style, types and commitlint, from the last 50 non-merge subjects on HEAD) and `hooks` (committed managers only; local `.git/hooks` are ignored).
  An omitted key = unknown (too few samples or nothing to parse), never guessed. "Dominant" = ≥60%, else `mixed`; commit style is `conventional` at ≥80%, else `free-form` (`unknown` with no commits). Examples are real files to cite.
- Warnings name duplicated packages (e.g. a copy of an app at two paths). Ask which copy is live before editing.

## Staying fresh

- `pre-commit` regenerates the map and stages it, so it lands in the same commit as the code. This only happens when the map lives in that repo; sub-repos just refresh their local copy.
- `post-merge` / `post-checkout` regenerate it after pulls and branch switches.
- When the shape changes (new app, module, route group or migration folder), the change is appended to **Needs review**. A changed convention label does too (app `x`: convention `tests.suffix` changed `.spec` → `.test` …; repo lines say to update the `<app>-rules` of its apps). Example files, commit types and lint paths never trigger it. The owner of the Tier 2 skills (`agent-architect --refresh`, or the convergence step of `multi-agent-feature-development`) updates the affected `<app>-rules` / `<app>-new-module` skills, then runs `MAP --ack`.
- Commit facts come from `HEAD`, so `--check` can go stale right after a commit that changes the style or types, until the next `MAP`.
- If a repo uses `core.hooksPath` (e.g. husky), `--install-hooks` doesn't touch it. It prints the line to add to your hook files instead.

## Rules

- Never edit the generated map files by hand (only `codebase-map.config.json`); rerun `MAP`.
- In a worker brief, item 4 (code pointers) comes from `MAP --module`, and item 7 (scope) comes from `AGENTS.md` → Ownership.
