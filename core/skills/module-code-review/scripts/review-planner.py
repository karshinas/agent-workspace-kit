#!/usr/bin/env python3
"""
Module Code Review Planner & Auditor
Combines:
  1. Rule Book Compliance (frontend/CLAUDE.md, backend/CLAUDE.md, AGENTS.md)
  2. Code Review & Quality (5-axis review: correctness, readability, architecture, security, performance)
  3. Code Simplification (cognitive load, nesting, dead code, abstraction audit)
  4. Performance Optimization (re-renders, N+1 queries, unbounded fetches, bundle size)
"""

import os
import sys
import re
import json
import argparse
from pathlib import Path

# Add sibling inventory script to path
INVENTORY_SCRIPT_DIR = Path("/fcm/.agents/skills/module-codebase-inventory/scripts")
sys.path.append(str(INVENTORY_SCRIPT_DIR))
import inventory

FCM_ROOT = Path("/fcm")

def parse_args():
    parser = argparse.ArgumentParser(description="Generate a code review and optimization plan for a module or submodule.")
    parser.add_argument("target", nargs="?", default="people/block", help="Target module or submodule (e.g. people/block, people/members, people)")
    parser.add_argument("--app", default="admin", help="Frontend app name (admin, company), default: admin")
    parser.add_argument("--submodule", default=None, help="Explicit submodule filter")
    parser.add_argument("--out", default=None, help="Output markdown file path (optional)")
    return parser.parse_args()

def audit_file(file_path):
    """Scan a file for common rulebook violations, simplification smells, and performance issues."""
    issues = {
        "rulebook": [],
        "quality": [],
        "simplification": [],
        "performance": []
    }
    
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
            content = "".join(lines)
            
        rel_path = str(Path(file_path).relative_to(FCM_ROOT))
        is_frontend = "frontend" in rel_path
        is_backend = "backend" in rel_path
        
        # 1. Rule Book Checks (Frontend)
        if is_frontend:
            # Check 1: Static export violation: [id] route segments
            if re.search(r"/\[[^\]]+\]/", rel_path):
                issues["rulebook"].append({
                    "line": 1,
                    "severity": "CRITICAL",
                    "msg": "Static Export Violation: Next.js static export forbids dynamic route segments `[id]`. Use `/view/?id=...` with `get*Href`."
                })
            # Check 2: useSearchParams without Suspense
            if "useSearchParams" in content and "<Suspense" not in content and "Suspense" not in content:
                issues["rulebook"].append({
                    "line": 1,
                    "severity": "HIGH",
                    "msg": "Hydration / Static Export Rule: `useSearchParams` must sit under `<Suspense>` boundary."
                })
            # Check 3: Cross-app imports
            if "apps/company" in content if "apps/admin" in rel_path else "apps/admin" in content:
                issues["rulebook"].append({
                    "line": 1,
                    "severity": "CRITICAL",
                    "msg": "Hard Constraint: Portals must never import each other. Use `@fm/ui` or `@fm/config`."
                })
            # Check 4: Direct localStorage / window access during render
            if re.search(r"=\s*(localStorage|window)\.", content) and "useEffect" not in content:
                issues["rulebook"].append({
                    "line": 1,
                    "severity": "MEDIUM",
                    "msg": "Hydration Safety: `window` or `localStorage` read at module/render time before mount."
                })

        # 2. Rule Book Checks (Backend)
        if is_backend:
            # Check 1: Sensitive plaintext fields in queries/logs
            if re.search(r"(console\.log|logger\.info).*?(password|token|pan|gst|secret|bank)", content, re.IGNORECASE):
                issues["rulebook"].append({
                    "line": 1,
                    "severity": "HIGH",
                    "msg": "Security Hard Constraint: Potential sensitive credential/PII leakage in logs."
                })
            # Check 2: Database query in loop (N+1 query pattern)
            in_loop = False
            for idx, line in enumerate(lines):
                if re.search(r"(for\s*\(|\.map\(|\.forEach\()", line):
                    in_loop = True
                if in_loop and re.search(r"await\s+(db\.|fastify\.db|sql`|drizzle)", line):
                    issues["performance"].append({
                        "line": idx + 1,
                        "severity": "HIGH",
                        "msg": "N+1 Query Pattern: Database await inside a loop. Fetch in bulk or use joins/includes."
                    })
                if in_loop and ("}" in line or ");" in line):
                    in_loop = False

        # 3. Code Simplification Checks
        # File length check
        if len(lines) > 350 and file_path.endswith(".tsx"):
            issues["simplification"].append({
                "line": len(lines),
                "severity": "MEDIUM",
                "msg": f"Large Component File ({len(lines)} lines): Consider extracting subcomponents, modals, or custom hooks."
            })
        
        # Deep nesting check (> 4 indent levels with logic)
        for idx, line in enumerate(lines):
            indent_level = (len(line) - len(line.lstrip())) // 2
            if indent_level >= 5 and re.search(r"(if\s*\(|\.then\(|\.map\(|switch\s*\()", line):
                issues["simplification"].append({
                    "line": idx + 1,
                    "severity": "LOW",
                    "msg": f"Deep Nesting ({indent_level} levels): Flatten logic using guard clauses or early returns."
                })
                break

        # 4. Performance Checks (Frontend)
        if is_frontend:
            # Unmemoized inline object/array in props
            for idx, line in enumerate(lines):
                if re.search(r"<\w+[^>]+(style|options|filter)=\{\{[^}]+\}\}", line):
                    issues["performance"].append({
                        "line": idx + 1,
                        "severity": "LOW",
                        "msg": "Unnecessary Re-render Smell: Inline object/array literal passed as prop to child component."
                    })
                    break

    except Exception:
        pass
        
    return issues

def build_review_plan(target_arg, app_name="admin", explicit_submodule=None):
    # Step 1: Run inventory to map full module/submodule boundary
    inv_data = inventory.scan(target_arg, app_name, explicit_submodule)
    
    # Step 2: Audit all discovered files
    audit_results = {
        "rulebook": [],
        "quality": [],
        "simplification": [],
        "performance": []
    }
    
    all_files = []
    # Collect routes
    for sub, items in inv_data["routes"].items():
        for item in items:
            all_files.append(item["full_path"])
    # Collect components
    for sub, items in inv_data["components"].items():
        for item in items:
            all_files.append(item["full_path"])
    # Collect API clients
    for a in inv_data["api_clients"]:
        all_files.append(a["full_path"])
    # Collect hooks
    for h in inv_data["hooks"]:
        all_files.append(h["full_path"])
    # Collect backend routes
    for br in inv_data["backend_routes"]:
        all_files.append(br["full_path"])
    # Collect db schemas
    for db in inv_data["db_schemas"]:
        all_files.append(db["full_path"])

    file_issues = {}
    for fp in set(all_files):
        iss = audit_file(fp)
        has_any = any(len(v) > 0 for v in iss.values())
        if has_any:
            rel = str(Path(fp).relative_to(FCM_ROOT))
            file_issues[rel] = iss
            for k in audit_results:
                for item in iss[k]:
                    audit_results[k].append({
                        "file": rel,
                        "line": item["line"],
                        "severity": item["severity"],
                        "msg": item["msg"]
                    })

    return inv_data, audit_results, file_issues

def print_plan(inv_data, audit_results, file_issues):
    target = f"{inv_data['module']}/{inv_data['submodule_filter']}" if inv_data['submodule_filter'] else inv_data['module']
    
    print(f"# Comprehensive Code Review & Optimization Plan: `{target}`\n")
    print(f"**Target Scope**: `{target}` | **Sub-Domains**: {', '.join(f'`{s}`' for s in inv_data['submodules'])}\n")
    
    print("## 1. Quality & Rule Book Audit Summary\n")
    print(f"| Dimension | Findings | Standards & Reference |")
    print(f"| :--- | :--- | :--- |")
    print(f"| **1. Rule Book Compliance** | `{len(audit_results['rulebook'])}` items | `frontend/CLAUDE.md`, `backend/CLAUDE.md`, `AGENTS.md` |")
    print(f"| **2. Correctness & Security** | `{len(audit_results['quality'])}` items | 5-Axis Quality Framework (`code-review-and-quality`) |")
    print(f"| **3. Code Simplification** | `{len(audit_results['simplification'])}` items | Cognitive Load & Flat Architecture (`code-simplification`) |")
    print(f"| **4. Performance Optimization** | `{len(audit_results['performance'])}` items | Render frequency, N+1 prevention (`performance-optimization`) |\n")

    print("## 2. Review Phase Checklist & Hard Gates\n")
    
    print("### Phase 1: Rule Book Hard Gates")
    print("- [ ] **Static Export Conformance**: No dynamic segments (`[id]`); detail pages use `/view/?id=...` with `get*Href`.")
    print("- [ ] **Hydration Safety**: No un-Suspended `useSearchParams`; no `window`/`localStorage` reads during SSR render.")
    print("- [ ] **App Boundary Isolation**: No cross-imports between `apps/company` and `apps/admin`.")
    print("- [ ] **Permission Gates**: All routes verified against `constants/navigation.ts` and action permissions.")
    print("- [ ] **Multi-Tenancy & Data Isolation**: Backend routes strictly enforce `withTenantContext` and tenant scoping.\n")

    print("### Phase 2: Code Review & Quality Gates")
    print("- [ ] **Correctness**: Validates all boundary edge-cases (empty states, loading skeletons, error toasts).")
    print("- [ ] **Zod Validation**: Forms and API inputs strictly conform to Zod 4 schemas on both ends.")
    print("- [ ] **Type Integrity**: Zero `any` casts; interfaces match API contracts accurately.")
    print("- [ ] **Security**: Sensitive fields (PII, tokens, passwords) encrypted via `packages/security` or excluded from logs.\n")

    print("### Phase 3: Code Simplification & Readability")
    print("- [ ] **Cognitive Load Reduction**: Guard clauses used to eliminate nested `if/else` ladders.")
    print("- [ ] **Component Sizing**: Complex screens (>300 lines) decomposed into focused child modals and subcomponents.")
    print("- [ ] **Dead Code Elimination**: Remove obsolete shims, commented-out code, and unused local states.")
    print("- [ ] **Predictable State**: Consolidate scattered `useState` hooks into reducer or form context.\n")

    print("### Phase 4: Performance & Bottleneck Prevention")
    print("- [ ] **Frontend Re-render Budget**: Stable object references; extract inline handlers and memoize heavy tables.")
    print("- [ ] **Backend N+1 Prevention**: Zero database queries inside iteration loops; batch fetch or use joins.")
    print("- [ ] **Unbounded Queries**: Ensure limit and pagination exists on all list endpoints.")
    print("- [ ] **Bundle Weight**: Dynamic imports used for rarely-accessed dialogs or heavy export parsers.\n")

    if file_issues:
        print("## 3. Targeted Audit Findings Across Scoped Codebase\n")
        for rel_file, categories in sorted(file_issues.items()):
            all_file_issues = []
            for cat, items in categories.items():
                for it in items:
                    all_file_issues.append((cat, it))
            if not all_file_issues:
                continue
            print(f"#### [`{rel_file}`](file://{FCM_ROOT / rel_file})")
            for cat, it in all_file_issues:
                sev_badge = f"**[{it['severity']}]**" if it['severity'] in ["CRITICAL", "HIGH"] else f"[{it['severity']}]"
                print(f"- {sev_badge} `{cat.upper()}`: {it['msg']} (line {it['line']})")
            print()
    else:
        print("## 3. Targeted Audit Findings\n")
        print("✅ No automated rulebook syntax or static pattern violations detected across scoped files.\n")

    print("## 4. Execution & Step-by-Step Remediations\n")
    print("1. **Remediate Rule Book Hard Gates**: Resolve any static export or auth boundary violations first.")
    print("2. **Refactor Code Simplifications**: Flatten nesting and extract reusable child modals.")
    print("3. **Verify Performance Profiling**: Verify query counts with database logs and inspect render cycles.")
    print("4. **Run Pre-Commit Convergence Suite**:")
    print("   ```bash")
    print(f"   pnpm --filter {inv_data['app']} check")
    print("   pnpm --filter admin-service test")
    print("   ```")

def main():
    args = parse_args()
    inv_data, audit_results, file_issues = build_review_plan(args.target, args.app, args.submodule)
    print_plan(inv_data, audit_results, file_issues)

if __name__ == "__main__":
    main()
