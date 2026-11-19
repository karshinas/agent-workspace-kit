#!/usr/bin/env python3
"""
Module Codebase Inventory Tool
Scans and maps all .tsx and .ts files for a given functional module or submodule.
Supports:
  - Full module: python3 inventory.py people
  - Submodule path syntax: python3 inventory.py people/block or people/blocks
  - Submodule flag syntax: python3 inventory.py people --submodule blocks
"""

import os
import sys
import re
import json
import argparse
from pathlib import Path

FCM_ROOT = Path("/fcm")
FRONTEND_ROOT = FCM_ROOT / "frontend"
BACKEND_ROOT = FCM_ROOT / "backend"

def parse_args():
    parser = argparse.ArgumentParser(description="Map all codebase files (.ts, .tsx) for a module or submodule.")
    parser.add_argument("target", nargs="?", default="people", help="Module or submodule path (e.g. people, people/block, people/members)")
    parser.add_argument("--app", default="admin", help="Frontend app name (admin, company), default: admin")
    parser.add_argument("--submodule", default=None, help="Explicit submodule filter (e.g. blocks, members, staff)")
    parser.add_argument("--json", action="store_true", help="Output results in JSON format")
    return parser.parse_args()

def normalize_name(name):
    """Normalize singular/plural variations for fuzzy matching."""
    n = name.lower().strip()
    if n.endswith("ies"):
        return n[:-3] + "y"
    if n.endswith("es") and len(n) > 4:
        return n[:-2]
    if n.endswith("s") and len(n) > 3:
        return n[:-1]
    return n

def extract_imports(file_path):
    """Extract @/lib and @/hooks imports from a .ts or .tsx file."""
    imports = {"apis": set(), "hooks": set(), "utils": set(), "raw_endpoints": set()}
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            matches = re.findall(r"from\s+['\"](@/(?:lib|hooks)/[^'\"]+)['\"]", content)
            for m in matches:
                if "/hooks/" in m:
                    imports["hooks"].add(m.replace("@/hooks/", ""))
                elif "-api" in m or "/api" in m:
                    imports["apis"].add(m.replace("@/lib/", ""))
                else:
                    imports["utils"].add(m.replace("@/lib/", ""))
            
            endpoints = re.findall(r"['\"](/api/v1/[a-zA-Z0-9_\-/]+)['\"]", content)
            for ep in endpoints:
                imports["raw_endpoints"].add(ep)
    except Exception:
        pass
    return imports

SUBMODULE_ALIASES = {
    "block": ["block", "unit", "floor", "lease", "occupancy", "project"],
    "blocks": ["block", "unit", "floor", "lease", "occupancy", "project"],
    "unit": ["block", "unit", "floor", "lease", "occupancy", "project"],
    "units": ["block", "unit", "floor", "lease", "occupancy", "project"],
    "member": ["member", "resident", "owner", "tenant", "household", "move-request"],
    "members": ["member", "resident", "owner", "tenant", "household", "move-request"],
    "committee": ["committee", "office-bearer", "election", "gbm"],
    "staff": ["staff", "roster", "shift", "attendance"],
    "user": ["user", "role", "permission", "portal-user"],
    "users": ["user", "role", "permission", "portal-user"],
    "tenancy": ["tenancy", "tenancies", "lease", "occupancy"],
    "tenancies": ["tenancy", "tenancies", "lease", "occupancy"]
}

def scan(target_arg, app_name="admin", explicit_submodule=None):
    if "/" in target_arg:
        parts = target_arg.split("/", 1)
        module_name = parts[0]
        submodule_filter = parts[1]
    else:
        module_name = target_arg
        submodule_filter = explicit_submodule

    admin_app_dir = FRONTEND_ROOT / "apps" / app_name / "src"
    
    # 1. Routes
    routes_base = admin_app_dir / "app" / "(portal)" / module_name
    if not routes_base.exists():
        routes_base = admin_app_dir / "app" / module_name
    
    # 2. Components
    components_base = admin_app_dir / "components" / module_name
    
    all_discovered_submodules = set()
    routes_by_sub = {}
    
    if routes_base.exists():
        for root, dirs, files in os.walk(routes_base):
            rel = os.path.relpath(root, routes_base)
            ts_files = [f for f in files if f.endswith((".ts", ".tsx"))]
            if not ts_files:
                continue
            sub = rel.split(os.sep)[0] if rel != "." else "root"
            all_discovered_submodules.add(sub)
            if sub not in routes_by_sub:
                routes_by_sub[sub] = []
            for f in sorted(ts_files):
                full_p = os.path.join(root, f)
                routes_by_sub[sub].append({
                    "file": f,
                    "rel_path": str(Path(full_p).relative_to(FCM_ROOT)),
                    "full_path": full_p,
                    "subpath": rel if rel != "." else ""
                })

    components_by_sub = {}
    if components_base.exists():
        for root, dirs, files in os.walk(components_base):
            rel = os.path.relpath(root, components_base)
            ts_files = [f for f in files if f.endswith((".ts", ".tsx"))]
            if not ts_files:
                continue
            sub = rel.split(os.sep)[0] if rel != "." else "root"
            all_discovered_submodules.add(sub)
            if sub not in components_by_sub:
                components_by_sub[sub] = []
            for f in sorted(ts_files):
                full_p = os.path.join(root, f)
                components_by_sub[sub].append({
                    "file": f,
                    "rel_path": str(Path(full_p).relative_to(FCM_ROOT)),
                    "full_path": full_p,
                    "subpath": rel if rel != "." else ""
                })

    active_submodules = sorted(list(all_discovered_submodules))
    if submodule_filter:
        norm_filter = normalize_name(submodule_filter)
        active_submodules = [
            s for s in active_submodules
            if normalize_name(s) == norm_filter or norm_filter in normalize_name(s)
        ]
        routes_by_sub = {k: v for k, v in routes_by_sub.items() if k in active_submodules}
        components_by_sub = {k: v for k, v in components_by_sub.items() if k in active_submodules}

    imported_apis = set()
    imported_hooks = set()
    imported_utils = set()
    raw_endpoints = set()
    submodule_apis = {}

    all_scan_items = []
    for sub in active_submodules:
        for item in routes_by_sub.get(sub, []):
            all_scan_items.append((sub, item))
        for item in components_by_sub.get(sub, []):
            all_scan_items.append((sub, item))

    for sub, item in all_scan_items:
        imps = extract_imports(item["full_path"])
        imported_apis.update(imps["apis"])
        imported_hooks.update(imps["hooks"])
        imported_utils.update(imps["utils"])
        raw_endpoints.update(imps["raw_endpoints"])
        
        if sub not in submodule_apis:
            submodule_apis[sub] = set()
        submodule_apis[sub].update(imps["apis"])

    alias_keywords = set()
    if submodule_filter:
        norm_sub = normalize_name(submodule_filter)
        alias_keywords.add(norm_sub)
        alias_keywords.add(submodule_filter.lower())
        for k, aliases in SUBMODULE_ALIASES.items():
            if normalize_name(k) == norm_sub:
                alias_keywords.update(aliases)
    else:
        alias_keywords.add(module_name)
        for s in active_submodules:
            alias_keywords.add(normalize_name(s))
            for k, aliases in SUBMODULE_ALIASES.items():
                if normalize_name(k) == normalize_name(s):
                    alias_keywords.update(aliases)

    lib_dir = admin_app_dir / "lib"
    frontend_api_files = []
    if lib_dir.exists():
        for api_name in sorted(imported_apis):
            target = lib_dir / f"{api_name}.ts"
            if target.exists():
                frontend_api_files.append({
                    "name": target.name,
                    "full_path": str(target),
                    "rel_path": str(target.relative_to(FCM_ROOT))
                })
                api_imps = extract_imports(target)
                raw_endpoints.update(api_imps["raw_endpoints"])
        
        if submodule_filter:
            for lf in lib_dir.glob("*-api.ts"):
                if any(ak in lf.name.lower() for ak in alias_keywords):
                    if not any(f["name"] == lf.name for f in frontend_api_files):
                        frontend_api_files.append({
                            "name": lf.name,
                            "full_path": str(lf),
                            "rel_path": str(lf.relative_to(FCM_ROOT))
                        })

    hooks_dir = admin_app_dir / "hooks"
    frontend_hooks = []
    if hooks_dir.exists():
        for hook_name in sorted(imported_hooks):
            target = hooks_dir / f"{hook_name}.ts"
            if target.exists():
                frontend_hooks.append({
                    "name": target.name,
                    "full_path": str(target),
                    "rel_path": str(target.relative_to(FCM_ROOT))
                })
        if submodule_filter:
            for hf in hooks_dir.glob("use-*.ts"):
                if any(ak in hf.name.lower() for ak in alias_keywords):
                    if not any(h["name"] == hf.name for h in frontend_hooks):
                        frontend_hooks.append({
                            "name": hf.name,
                            "full_path": str(hf),
                            "rel_path": str(hf.relative_to(FCM_ROOT))
                        })

    backend_routes = []
    backend_routes_dir = BACKEND_ROOT / "apps" / "admin-service" / "src" / "routes"
    
    for ep in raw_endpoints:
        parts = ep.strip("/").split("/")
        if len(parts) >= 3:
            alias_keywords.add(parts[2])

    if backend_routes_dir.exists():
        for r_dir in backend_routes_dir.iterdir():
            if r_dir.is_dir():
                d_name = r_dir.name
                norm_d = normalize_name(d_name)
                if any(ak in d_name or normalize_name(ak) in norm_d or norm_d in ak for ak in alias_keywords if len(ak) > 3):
                    for rf in r_dir.glob("*.ts"):
                        backend_routes.append({
                            "route_group": d_name,
                            "file": rf.name,
                            "full_path": str(rf),
                            "rel_path": str(rf.relative_to(FCM_ROOT))
                        })

    db_schemas = []
    db_tenant_src = BACKEND_ROOT / "packages" / "db-tenant" / "src"
    if db_tenant_src.exists():
        for sf in db_tenant_src.glob("*.ts"):
            name = sf.name
            core_name = name.replace("association-", "").replace(".ts", "")
            norm_core = normalize_name(core_name)
            if any(ak in name or normalize_name(ak) in norm_core or norm_core in ak for ak in alias_keywords if len(ak) > 3):
                db_schemas.append({
                    "file": sf.name,
                    "full_path": str(sf),
                    "rel_path": str(sf.relative_to(FCM_ROOT))
                })

    return {
        "module": module_name,
        "submodule_filter": submodule_filter,
        "app": app_name,
        "submodules": active_submodules,
        "routes": routes_by_sub,
        "components": components_by_sub,
        "submodule_apis": {k: sorted(list(v)) for k, v in submodule_apis.items()},
        "api_clients": sorted(frontend_api_files, key=lambda x: x["name"]),
        "hooks": sorted(frontend_hooks, key=lambda x: x["name"]),
        "backend_routes": sorted(backend_routes, key=lambda x: (x["route_group"], x["file"])),
        "db_schemas": sorted(db_schemas, key=lambda x: x["file"]),
        "endpoints": sorted(list(raw_endpoints))
    }

def print_markdown(data):
    mod = data["module"]
    sub_title = f"`{mod}/{data['submodule_filter']}`" if data['submodule_filter'] else f"`{mod}`"
    print(f"# Codebase Inventory: {sub_title}\n")
    print(f"**Application**: `frontend/apps/{data['app']}` | **Active Scope**: {', '.join(f'`{s}`' for s in data['submodules'])}\n")
    
    total_pages = sum(len(v) for v in data["routes"].values())
    total_comps = sum(len(v) for v in data["components"].values())
    total_apis = len(data["api_clients"])
    total_hooks = len(data["hooks"])
    total_backend = len(data["backend_routes"]) + len(data["db_schemas"])
    
    print(f"> **Scoped Summary**: {total_pages} Route pages | {total_comps} Components | {total_apis} Frontend APIs | {total_hooks} Hooks | {total_backend} Backend & DB files\n")
    
    print("## 1. Routes & Components Breakdown\n")
    for sub in data["submodules"]:
        print(f"### Sub-Domain: `{sub}`\n")
        
        sub_routes = data["routes"].get(sub, [])
        if sub_routes:
            print("**🌐 Routes & Pages**:")
            for r in sub_routes:
                subpath = f" (`{r['subpath']}`)" if r['subpath'] else ""
                print(f"  - [{r['file']}](file://{r['full_path']}){subpath}")
            print()
            
        sub_comps = data["components"].get(sub, [])
        if sub_comps:
            print("**🧩 Components & Children**:")
            for c in sub_comps:
                is_sub = f" (`{c['subpath']}`)" if c['subpath'] and c['subpath'] != sub else ""
                print(f"  - [{c['file']}](file://{c['full_path']}){is_sub}")
            print()
            
        sub_api_names = data["submodule_apis"].get(sub, [])
        if sub_api_names:
            print(f"**🔌 Directly Imported API Clients**:")
            for a in sub_api_names:
                full_api_path = FRONTEND_ROOT / "apps" / data["app"] / "src" / "lib" / f"{a}.ts"
                if full_api_path.exists():
                    print(f"  - [{a}.ts](file://{full_api_path})")
                else:
                    print(f"  - `{a}`")
            print()

    print("## 2. Associated Frontend APIs & Hooks (`.ts`)\n")
    if data["api_clients"]:
        print("### API Clients (`src/lib/*-api.ts`)")
        for a in data["api_clients"]:
            print(f"- [{a['name']}](file://{a['full_path']})")
        print()

    if data["hooks"]:
        print("### Custom Hooks (`src/hooks/use-*.ts`)")
        for h in data["hooks"]:
            print(f"- [{h['name']}](file://{h['full_path']})")
        print()

    print("## 3. Associated Backend Routes & Schemas (`.ts`)\n")
    if data["backend_routes"]:
        print("### Backend Fastify Routes (`admin-service/src/routes`)")
        current_group = ""
        for br in data["backend_routes"]:
            if br["route_group"] != current_group:
                current_group = br["route_group"]
                print(f"- **`{current_group}/`**")
            print(f"  - [{br['file']}](file://{br['full_path']})")
        print()

    if data["db_schemas"]:
        print("### Database Schemas (`db-tenant/src/`)")
        for db in data["db_schemas"]:
            print(f"- [{db['file']}](file://{db['full_path']})")
        print()

def main():
    args = parse_args()
    data = scan(args.target, args.app, args.submodule)
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print_markdown(data)

if __name__ == "__main__":
    main()
