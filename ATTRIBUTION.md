# Attribution & Third-Party Credits

`agent-workspace-kit` builds upon ideas and open-source contributions from the AI engineering community. We believe in transparency and honoring original authors.

---

## Upstream Project: `addyosmani/agent-skills`

A significant portion of the **Tier 3 (Engineering Craftsmanship)** skills included in this kit are derived from or adapted from [Addy Osmani's `agent-skills`](https://github.com/addyosmani/agent-skills), licensed under the **MIT License**.

### Derived Skills & Workflows
The following skills originate from or adapt workflows published in `addyosmani/agent-skills`:

- `using-agent-skills`
- `interview-me`
- `idea-refine`
- `spec-driven-development`
- `planning-and-task-breakdown`
- `incremental-implementation`
- `test-driven-development`
- `code-review-and-quality`
- `code-simplification`
- `debugging-and-error-recovery`
- `doubt-driven-development`
- `constraint-driven-development`
- `context-engineering`
- `source-driven-development`
- `api-and-interface-design`
- `frontend-ui-engineering`
- `accessibility-engineering`
- `browser-testing-with-devtools`
- `security-and-hardening`
- `performance-optimization`
- `observability-and-instrumentation`
- `git-workflow-and-versioning`
- `ci-cd-and-automation`
- `deprecation-and-migration`
- `documentation-and-adrs`
- `shipping-and-launch`

We extend our sincere thanks to **Addy Osmani** and the contributors to `agent-skills` for establishing these foundational quality gates and engineering practices for AI coding agents.

---

## Original Components in `agent-workspace-kit`

The following systems and workflows are original creations built specifically for `agent-workspace-kit`:

1. **Herdr Multi-Agent Orchestration & Protocol (`Tier 1`)**:
   - Terminal-based multi-agent coordination (`pm`, `tech-lead`, `developer`, `reviewer`, `qa`, `git-sync`, `ticket-analyst`).
   - Cross-engine quota failover system (Claude Code ↔ Google Antigravity ↔ OpenAI Codex).
   - `herdr-protocol`, `multi-agent-feature-development`, `jira-work`, `jira-test`, `verify-ui`.

2. **SDLC Pre-Code Analysis Pipeline (`Tier 0`)**:
   - `intake-analyzer` (visual HTML overview from PRDs/Figma/HTML).
   - `gap-analyzer` (story-driven gap scenarios and edge-case discovery).
   - `architecture-advisor` (stack scoring against drivers, Mermaid architecture & ADR generation).
   - `user-stories` and `jira-ticket` generators.

3. **Workspace Mapping & Tooling (`Tier 2` & Core)**:
   - `codebase-map` standard-library AST scanner with interactive Mermaid diagrams and git hook synchronization.
   - `agent-architect` dynamic project bootstrapper and Tier 2 per-project rule generator.
   - Voice coaching and push-to-talk CLI utilities.
