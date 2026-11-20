# Visual HTML Report Standard

Standard layout and presentation rules for SDLC analysis artifacts (`intake-analyzer`, `gap-analyzer`, `architecture-advisor`).

## Key Principles
- Visual first: interactive Mermaid diagrams, summary KPI cards, and clear typography.
- Self-contained: standalone HTML with embedded styles and script loaders (Mermaid JS from CDN or inline SVG).
- Story-driven: every requirement or gap is illustrated as a concrete scenario or flow.

## Common Sections
1. **Header & Meta**: Project title, date, author/engine, status badges.
2. **Executive Summary**: 3–5 key metrics (screens, roles, entities, gaps, drivers).
3. **Architecture / Flow Views**: Flowcharts, sequence diagrams, ER diagrams rendered via Mermaid.
4. **Structured Tables**: Collapsible or categorized findings with risk ratings (Critical, Major, Minor).
5. **Decisions & Next Steps**: Actionable guidance for the downstream phase.
