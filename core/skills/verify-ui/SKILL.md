---
name: verify-ui
description: Comprehensive UI, functional, and API verification workflow comparing local application against design references using Playwright, inspecting frontend/backend code, and generating evidence-based QA reports.
---

# UI, Functional & API Verification Workflow

A standardized, reusable end-to-end verification framework for modules and screens across the application.

## 1. Verification Scope & Design Reference Alignment

1. **Design Reference**:
   - Reference source: Interactive APT360 prototype (`https://claude.ai/artifact/JyjEJ8W9gYGvAT7ti9j1SX`) and/or local HTML exported screens in `/fcm/designs/` (e.g. `AsUnits.html`, `AsMembers.html`, `AsCommittee.html`, `AsUsers.html`, `AsStaff.html`).
   - For every screen in scope, identify the corresponding design view, layout structure, typography, button placements, cards, tables, modals, filters, and states.
   - If a screen or state is absent in the design artifact, mark as `Design Reference Unavailable` rather than an assumed defect.

2. **Inventory Creation**:
   - Map module routes, sub-routes, modals, drawer components, actions, and user journeys.
   - Trace API endpoints and data models associated with each screen.

## 2. Environment & Service Readiness

1. **Service Check**:
   - Backend APIs (Admin :9003, Mobile :9002, Company :9001).
   - Frontend Portal (:5601 for Admin, :5600 for Company).
   - Verify health endpoints (`curl -s http://localhost:9003/health`).

2. **Playwright Automation Setup**:
   - Use Playwright with Chrome/Chromium (`channel: "chrome"` or system browser).
   - Authenticate cleanly via session storage (`admin-state.json` or direct login via UI/API).
   - Set consistent viewport (e.g. 1440x900 desktop, responsive checks at 1024x768 and mobile if applicable).

## 3. Frontend Source Code & Mock Data Inspection

Before and alongside UI testing, inspect the frontend repository:
1. **Component & Route Inspection**: Check page components, subcomponents, forms, and dialogs.
2. **Data Source Verification**:
   - Check whether data is fetched via React Query, custom hooks, or API client calls (`/api/...`).
   - Detect dummy, mocked, or hardcoded data (e.g. `const mockData = [...]`, static arrays, hardcoded counts, placeholder strings, simulated delay timeouts).
   - Check if mutation actions (Create, Update, Delete, Status change) make actual HTTP requests or only update local React state.

## 4. Playwright Visual & Layout Verification

Compare running app against design references:
1. **Layout & Visual Hierarchy**:
   - Header, breadcrumbs, sidebar navigation, page titles, action buttons.
   - Typography (font size, weights, line heights), color palette, borders, border radii, shadows.
   - Table columns, headers, action menus, badges, pill tags, and alignment.
   - Modal/dialog styling, backdrop, widths, form grid layouts.
2. **Visual Evidence Collection**:
   - Capture clean screenshots of all key views, modals, error states, and discrepancies.
   - Save screenshots with descriptive filenames into `/fcm/log/<module-or-branch>/evidence/`.

## 5. Functional & User Journey Verification

Test complete user flows:
1. **Navigation & Breadcrumbs**: Verify routing, tab switches, back navigation, query parameters.
2. **Search, Filter & Sorting**:
   - Test text search with partial, full, and non-matching terms.
   - Test filter dropdowns (status, type, date range, category) individually and combined.
   - Verify sorting toggles (ascending/descending) across sortable columns.
   - Verify pagination controls (page size, next/prev, jump to page).
3. **Form Validation & Error States**:
   - Required field validation (submitting empty forms, blur events).
   - Format validation (email, phone number, numeric ranges, character limits).
   - Inline error messages and toast alerts.
4. **Action & Modal Workflows**:
   - Add/Create workflows: open modal, enter valid data, verify loading states and feedback.
   - Edit workflows: verify form pre-population, field editing, submission.
   - View details: verify data consistency between list item and detail view.
   - Delete/Deactivate workflows: check confirmation dialogs, cancellation, and execution.
5. **Data Modification Safety Guidelines**:
   - In production or shared environments, use non-destructive operations or clean up test records.
   - In local development, prefix test entities with `[TEST-QA]` and clean up or record IDs.

## 6. Backend API & Network Verification

Monitor browser network events during Playwright runs:
1. **Request Verification**:
   - Inspect method (GET, POST, PUT, PATCH, DELETE), endpoint path, and query parameters.
   - Inspect request payload structure and headers (Authorization bearer token, Content-Type).
2. **Response Verification**:
   - Validate HTTP status codes (200, 201, 204 vs unexpected 400, 401, 403, 404, 500).
   - Validate response schema and verify frontend renders API values rather than fallback defaults.
3. **Network Error Handling**:
   - Test UI resilience when network requests fail or return 500/404.

## 7. Issue Classification & Severity Assessment

Categorize all identified discrepancies:
- **Blocker / Critical**: Application crashes, broken navigation, blocked primary flows, unhandled 500 errors, security issues.
- **Major**: Functional defects, form submission failures, search/filter broken, API mutation not persisted, mock data disguising missing backend endpoints.
- **Minor**: Non-blocking functional quirks, sorting inconsistencies, minor validation gaps, missing empty states.
- **Cosmetic / Visual Deviation**: Design mismatch (color, spacing, font, alignment, icon difference), missing hover effects.

## 8. Structured QA Report Generation

Produce an evidence-based report containing:
1. **Executive Summary**: Pass/Fail rates, total issues by severity, readiness verdict.
2. **Module Coverage Matrix**: Screen-by-screen breakdown (Design Match, Functional Pass/Fail, API Integration Status, Mock/Real Data).
3. **Detailed Findings**: Step-by-step reproduction, expected vs actual behavior, API trace, source code location, and screenshot references.
4. **Recommendations & Action Items**: Prioritized fixes for developers.
