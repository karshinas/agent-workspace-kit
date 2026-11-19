#!/usr/bin/env python3
"""Workspace codebase map: apps, modules, routes and UI -> API -> DB links.

  map_workspace.py <workspace>                  write docs/codebase-map.{json,md,html}
  map_workspace.py <workspace> --check          exit 1 if the committed map is stale
  map_workspace.py <workspace> --module NAME    print one module's files, UI -> API -> DB
  map_workspace.py <workspace> --ack            clear the "Needs review" list
  map_workspace.py <workspace> --install-hooks  refresh the map on commit / merge / checkout

Scans tracked + untracked (not ignored) files of every git repo in the workspace, plus
loose folders. Standard library only. Output is deterministic (no timestamps), so the
files only change when the code's shape changes.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

OUT = "docs/codebase-map"
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "out", ".turbo", ".venv", "venv",
             "__pycache__", "coverage", ".cache", "vendor", "target", ".agents", ".claude",
             ".pytest_cache", ".mypy_cache", ".svelte-kit", ".nuxt", "playwright-report"}
SOURCE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".py", ".go"}
MANIFESTS = ("package.json", "pyproject.toml", "requirements.txt", "go.mod")
MAX_FILE_BYTES = 400_000

FRONTEND = {"next": "nextjs", "react": "react", "vue": "vue", "svelte": "svelte", "@angular/core": "angular",
            "nuxt": "nuxt", "@remix-run/react": "remix", "vite": "vite", "react-native": "react-native", "expo": "expo"}
BACKEND = {"fastify": "fastify", "express": "express", "@nestjs/core": "nestjs", "hono": "hono", "koa": "koa"}
DATA = {"drizzle-orm": "drizzle", "prisma": "prisma", "@prisma/client": "prisma", "typeorm": "typeorm",
        "mongoose": "mongoose", "sequelize": "sequelize", "knex": "knex", "kysely": "kysely"}
TESTING = {"@playwright/test": "playwright", "vitest": "vitest", "jest": "jest", "cypress": "cypress"}
PY_BACKEND = ("fastapi", "flask", "django")
PY_DATA = ("sqlalchemy", "alembic", "django")

CONTAINERS = {"components", "features", "modules", "routes", "controllers", "pages", "app", "views",
              "screens", "services", "handlers", "api", "domains", "routers", "endpoints"}
FILE_CONTAINERS = {"routes", "controllers", "handlers", "services", "routers", "endpoints", "api"}
GENERIC = {"api", "ui", "common", "shared", "lib", "util", "helper", "hook", "component", "provider",
           "style", "asset", "type", "index", "src", "app", "page", "route", "module", "feature", "core",
           "config", "test", "public", "static", "service", "controller", "model", "schema", "middleware",
           "plugin", "store", "context", "constant", "i18n", "locale", "layout", "v1", "v2", "main",
           "server", "client", "router", "handler", "view", "screen", "base", "auth-layout", "error",
           "not-found", "loading", "global", "root", "health", "spec", "mock", "fixture", "init"}

CALLEE = r"(?:\bfetch|\baxios(?:\.(?:get|post|put|patch|delete|request))?|\b\w+\.(?:get|post|put|patch|delete))(?:<[^>()]*>)?\(\s*"
CALL_RE = re.compile(CALLEE + r"""[`'"]([^`'"\s]+)""")
CALL_ID_RE = re.compile(CALLEE + r"([A-Za-z_]\w*)\s*[,)]")
CONST_RE = re.compile(r"""\b(?:const|let|var)\s+(\w+)\s*(?::\s*\w+)?\s*=\s*(?:[\w.]+\(\s*)?[`'"](/[^`'"\s]*)[`'"]""")
TEMPLATE_RE = re.compile(CALLEE + r"`\$\{(\w+)\}(/[^`\s]*)?`")
TEST_RE = re.compile(r"(\.|/)(test|spec)s?(\.|/)|(^|/)(e2e|__tests__|test-support|fixtures?|__mocks__)/")
RAW_API_RE = re.compile(r"""[`'"](/api/[^`'"\s?]*)""")
JS_ROUTE_RE = re.compile(r"""\.(get|post|put|patch|delete|all)\(\s*[`'"](/[^`'"]*)[`'"]""")
JS_URL_RE = re.compile(r"""\burl:\s*[`'"](/[^`'"]*)[`'"]""")
PY_ROUTE_RE = re.compile(r"""@\w+\.(get|post|put|patch|delete|route|api_route)\(\s*['"]([^'"]*)['"]""")
DJANGO_RE = re.compile(r"""\bpath\(\s*['"]([^'"]*)['"]""")
GO_ROUTE_RE = re.compile(r"""\.(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|HandleFunc|Handle)\(\s*"(/[^"]*)\"""")
SCHEMA_RE = re.compile(r"(^|/)(schema|schemas|models|entities|entity)(/|\.|$)|\.prisma$|[./_-]schema\.\w+$|\.(model|entity)\.\w+$")
MIGRATION_DIR_RE = re.compile(r"(^|/)(migrations|drizzle|alembic/versions)$")
ASSET_RE = re.compile(r"\.(png|jpe?g|svg|gif|webp|ico|css|scss|json|pdf|woff2?)$")


# ---------- files ----------

def find_repos(root: Path) -> list[Path]:
    repos = []
    for dirpath, dirnames, _ in os.walk(root):
        d = Path(dirpath)
        if (d / ".git").exists():
            repos.append(d)
        depth = len(d.relative_to(root).parts)
        dirnames[:] = sorted(n for n in dirnames if n not in SKIP_DIRS and depth < 3)
    return repos


def skipped(rel: str) -> bool:
    parts = rel.split("/")[:-1]
    return (any(p in SKIP_DIRS or p in {"fixtures", "__fixtures__"} or (p.startswith(".") and p != ".github") for p in parts)
            or rel.startswith(OUT))


def extract_calls(text: str) -> set[str]:
    consts = {m.group(1): m.group(2) for m in CONST_RE.finditer(text)}
    found = {m.group(1) for m in CALL_RE.finditer(text)} | {m.group(1) for m in RAW_API_RE.finditer(text)}
    found |= {consts[m.group(1)] for m in CALL_ID_RE.finditer(text) if m.group(1) in consts}
    found |= {consts.get(m.group(1), "") + (m.group(2) or "") for m in TEMPLATE_RE.finditer(text)}
    return {c for c in found if c.startswith("/") and not c.startswith("//") and not ASSET_RE.search(c)
            and url_segments(c) and url_segments(c)[0] != "*" and re.search(r"[a-z]", c)}


def list_files(root: Path) -> list[str]:
    files, repos = set(), find_repos(root)
    for repo in repos:
        out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                             capture_output=True, text=True)
        if out.returncode:
            continue
        for f in filter(None, out.stdout.split("\0")):
            p = repo / f
            if p.is_file():
                files.add(p.relative_to(root).as_posix())
    if root not in repos:
        for dirpath, dirnames, filenames in os.walk(root):
            d = Path(dirpath)
            dirnames[:] = [n for n in dirnames if n not in SKIP_DIRS and not (d / n / ".git").exists()]
            files.update((d / n).relative_to(root).as_posix() for n in filenames)
    return sorted(f for f in files if not skipped(f))


def read(root: Path, rel: str) -> str:
    p = root / rel
    try:
        if p.stat().st_size > MAX_FILE_BYTES:
            return ""
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


# ---------- names ----------

def singular(w: str) -> str:
    w = w.lower()
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("ses", "xes", "zes", "ches", "shes")) and len(w) > 4:
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def tokens(segment: str) -> list[str]:
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", segment)
    return [singular(t) for t in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", stem)]


def module_key(segment: str) -> str | None:
    if segment.startswith(("(", "[", "@", "_", ".", "+")):
        return None
    key = "-".join(tokens(segment))
    return None if not key or key in GENERIC or key.isdigit() else key


def has_key(seg_tokens: list[str], key: tuple[str, ...]) -> bool:
    n = len(key)
    return any(tuple(seg_tokens[i:i + n]) == key for i in range(len(seg_tokens) - n + 1))


# ---------- apps ----------

def load_manifest(root: Path, d: str) -> dict:
    base = root / d
    info = {"name": Path(d).name if d != "." else root.name, "deps": set(), "scripts": {}, "workspaces": False, "py": "", "go": ""}
    pj = base / "package.json"
    if pj.exists():
        try:
            data = json.loads(pj.read_text())
        except ValueError:
            data = {}
        info["name"] = data.get("name") or info["name"]
        info["deps"] = set(data.get("dependencies", {})) | set(data.get("devDependencies", {}))
        info["scripts"] = data.get("scripts", {})
        info["workspaces"] = bool(data.get("workspaces")) or (base / "pnpm-workspace.yaml").exists()
    for f in ("pyproject.toml", "requirements.txt"):
        if (base / f).exists():
            info["py"] += (base / f).read_text(errors="ignore").lower()
    if (base / "go.mod").exists():
        info["go"] = (base / "go.mod").read_text(errors="ignore")
        m = re.search(r"^module\s+(\S+)", info["go"], re.M)
        info["name"] = m.group(1) if m else info["name"]
    return info


def classify(info: dict, has_children: bool, files: list[str], root: Path) -> tuple[str, list[str]]:
    deps = info["deps"]
    stack = sorted({v for k, v in {**FRONTEND, **BACKEND, **DATA, **TESTING}.items() if k in deps})
    stack += [p for p in PY_BACKEND + PY_DATA if re.search(rf"\b{p}\b", info["py"])]
    if info["go"]:
        stack.append("go")
    if info["py"] or any(f.endswith(".py") for f in files[:50]):
        stack.append("python")
    stack = sorted(set(stack))
    if any(k in deps for k in BACKEND) or any(p in info["py"] for p in PY_BACKEND):
        kind = "backend"
    elif any(k in deps for k in FRONTEND):
        kind = "frontend"
    elif info["go"] and any("net/http" in read(root, f) or "gin-gonic" in info["go"] for f in files if f.endswith(".go")):
        kind = "backend"
    elif has_children or info["workspaces"]:
        kind = "workspace"
    else:
        kind = "library"
    return kind, stack


def owner(rel: str, app_dirs: list[str]) -> str | None:
    best = None
    for d in app_dirs:
        if d == "." or rel == d or rel.startswith(d + "/"):
            if best is None or len(d) > len(best):
                best = d
    return best


def rel_in(app: str, rel: str) -> str:
    return rel if app == "." else rel[len(app) + 1:]


def page_route(path_in_app: str) -> str | None:
    m = re.search(r"(?:^|/)app/(.*?)/?(?:page)\.(?:t|j)sx?$", path_in_app) or re.search(r"(?:^|/)routes/(.*?)/?\+page\.svelte$", path_in_app)
    if not m:
        m = re.search(r"(?:^|/)pages/(.*)\.(?:t|j)sx?$|(?:^|/)pages/(.*)\.vue$", path_in_app)
        if not m:
            return None
        inner = m.group(1) or m.group(2) or ""
        if inner.startswith(("api/", "_")) or "/_" in inner:
            return None
        inner = re.sub(r"(^|/)index$", "", inner)
    else:
        inner = m.group(1)
    segs = [s for s in inner.split("/") if s and not s.startswith(("(", "@"))]
    return "/" + "/".join(segs)


def route_group(path_in_app: str) -> str:
    parts = path_in_app.split("/")
    parent = parts[-2] if len(parts) > 1 else ""
    stem = re.sub(r"\.[^.]+$", "", parts[-1])
    return stem if parent in FILE_CONTAINERS or stem not in {"index", "routes", "route", "router", "handler", "handlers", "controller"} else parent


def url_segments(p: str) -> list[str]:
    out = []
    for s in p.split("?")[0].strip("/").split("/"):
        if s:
            out.append("*" if s.startswith((":", "{", "[", "$", "<", "*")) else s.lower())
    return out


def route_matches(call: str, route_path: str) -> int:
    """Match length when the call and route line up from the end (either side may carry an /api-style
    prefix the other adds at runtime); route params match anything. 0 = no match."""
    a, b = url_segments(call), url_segments(route_path)
    n = min(len(a), len(b))
    tail_a, tail_b = a[len(a) - n:], b[len(b) - n:]
    if not n or all(y == "*" for y in tail_b):
        return 0
    return n if all(x == y or y == "*" for x, y in zip(tail_a, tail_b)) else 0


def scan(root: Path) -> dict:
    files = list_files(root)
    manifest_dirs = sorted({str(Path(f).parent).replace("\\", "/") for f in files if Path(f).name in MANIFESTS})
    app_dirs = [d for d in manifest_dirs if not any(p in SKIP_DIRS for p in d.split("/"))]
    by_app = defaultdict(list)
    loose = []
    for f in files:
        o = owner(f, app_dirs)
        (by_app[o] if o else loose).append(f)

    apps, routes, calls, schemas, migration_dirs = {}, [], [], [], set()
    for d in app_dirs:
        info = load_manifest(root, d)
        has_children = any(o != d and (d == "." or o.startswith(d + "/")) for o in app_dirs)
        kind, stack = classify(info, has_children, by_app[d], root)
        layout = Counter()
        pages = []
        for f in by_app[d]:
            inner = rel_in(d, f)
            parts = inner.split("/")
            key = "/".join(parts[:3 if parts[0] == "src" else 2][:-1] or ["."]) if len(parts) > 1 else "."
            layout[key + "/"] += 1
            if MIGRATION_DIR_RE.search(str(Path(f).parent)):
                migration_dirs.add(str(Path(f).parent))
            if SCHEMA_RE.search(inner) and not re.search(r"\.(test|spec)\.", inner):
                schemas.append(f)
            if Path(f).suffix not in SOURCE_EXT:
                continue
            if kind == "frontend" and (r := page_route(inner)) is not None:
                pages.append({"route": r, "file": f})
            if TEST_RE.search(inner):
                continue
            text = read(root, f)
            if not text:
                continue
            if kind == "backend":
                found = [(m.group(1).upper(), m.group(2)) for m in JS_ROUTE_RE.finditer(text)]
                found += [("ANY", m.group(1)) for m in JS_URL_RE.finditer(text)]
                found += [(m.group(1).upper(), "/" + m.group(2).lstrip("/")) for m in PY_ROUTE_RE.finditer(text)]
                if f.endswith("urls.py"):
                    found += [("ANY", "/" + m.group(1)) for m in DJANGO_RE.finditer(text)]
                found += [(m.group(1).upper(), m.group(2)) for m in GO_ROUTE_RE.finditer(text)]
                group = route_group(inner)
                for method, path in sorted(set(found)):
                    full = path
                    # shortcut: router prefixes (app.use('/x', r), register(r, {prefix})) aren't resolved;
                    # a param-only path borrows its file's group name. Upgrade: parse prefix registrations.
                    if all(s == "*" for s in url_segments(path)):
                        full = f"/{group}{'' if path == '/' else path}"
                    routes.append({"app": d, "method": method, "path": full, "file": f, "group": group})
            elif kind in ("frontend", "library"):
                calls += [{"app": d, "path": c, "file": f} for c in sorted(extract_calls(text))]
        apps[d] = {"name": info["name"], "kind": kind, "stack": stack, "files": len(by_app[d]),
                   "commands": {k: v for k, v in sorted(info["scripts"].items())
                                if k in {"dev", "start", "build", "lint", "format:check", "typecheck", "test", "test:e2e", "e2e", "db:migrate", "db:seed", "check"}},
                   "layout": dict(sorted(layout.most_common(12))), "pages": sorted(pages, key=lambda p: p["route"]),
                   "package": info["name"], "deps": sorted(info["deps"])}

    by_name = defaultdict(list)
    for d, a in apps.items():
        by_name[a["package"]].append(d)
    warnings = [f"package `{n}` exists in {len(ds)} places: " + ", ".join(f"`{d}`" for d in ds)
                for n, ds in sorted(by_name.items()) if len(ds) > 1]

    def nearest(dep: str, d: str) -> str:
        return max(by_name[dep], key=lambda c: len(os.path.commonpath([c, d]) if d != "." and c != "." else ""))

    edges = set()
    for d, a in apps.items():
        for dep in a.pop("deps"):
            if dep in by_name and (t := nearest(dep, d)) != d:
                edges.add((d, t, "uses"))
    # Libraries count as API callers only when frontends use them and backends don't (e.g. an api-client package).
    used_by = defaultdict(set)
    for src, dst, _ in edges:
        used_by[dst].add(apps[src]["kind"])
    callers = {d for d, a in apps.items() if a["kind"] == "frontend" or
               (a["kind"] == "library" and "frontend" in used_by[d] and "backend" not in used_by[d])}
    calls = [c for c in calls if c["app"] in callers]

    for c in calls:
        best = max(((route_matches(c["path"], r["path"]), r) for r in routes), key=lambda x: x[0], default=(0, None))
        c["route"] = best[1]["file"] if best[0] else None
        if best[0]:
            edges.add((c["app"], best[1]["app"], "calls API"))

    modules = build_modules(files, apps, pages_all(apps), calls, routes, schemas)
    top = Counter(f.split("/")[0] for f in files if "/" in f)
    folders = {name: {"files": n, "apps": sorted(d for d in apps if d.split("/")[0] == name)} for name, n in sorted(top.items())}
    return {
        "apps": apps, "folders": folders, "edges": sorted([list(e) for e in edges]),
        "routes": sorted(routes, key=lambda r: (r["path"], r["method"], r["file"])),
        "calls": sorted(calls, key=lambda c: (c["path"], c["file"])),
        "schemas": sorted(set(schemas)), "migration_dirs": sorted(migration_dirs),
        "modules": modules, "loose_files": len(loose), "warnings": warnings,
    }


def pages_all(apps: dict) -> list[dict]:
    return [p for a in apps.values() for p in a["pages"]]


def build_modules(files, apps, pages, calls, routes, schemas) -> dict:
    candidates = Counter()
    for f in files:
        parts = f.split("/")
        for i, seg in enumerate(parts[:-1]):
            if seg not in CONTAINERS:
                continue
            j = i + 1
            while j < len(parts) - 1 and parts[j].startswith(("(", "@")):
                j += 1
            is_file = j == len(parts) - 1
            if is_file and seg not in FILE_CONTAINERS:
                continue
            if (k := module_key(parts[j])):
                candidates[k] += 1
    for r in routes:
        if (k := module_key(r["group"])):
            candidates[k] += 1
    seg_tokens = {f: [tokens(s) for s in f.split("/")] for f in files}
    modules = {}
    for key, _ in candidates.most_common(80):
        kt = tuple(key.split("-"))
        mfiles = [f for f in files if any(has_key(t, kt) for t in seg_tokens[f]) and not ASSET_RE.search(f)]
        if len(mfiles) < 2:
            continue
        mset = set(mfiles)
        mcalls = [c for c in calls if c["file"] in mset]
        route_files = sorted({c["route"] for c in mcalls if c["route"]} | {r["file"] for r in routes if r["file"] in mset})
        mpages = [p for p in pages if p["file"] in mset]
        mschemas = [s for s in schemas if s in mset]
        if not (mpages or mcalls or route_files or mschemas):
            continue  # UI building blocks (button, dialog, card…) are not feature modules
        modules[key] = {
            "apps": sorted({owner(f, list(apps)) or "-" for f in mfiles}),
            "files": mfiles,
            "pages": sorted({p["route"] for p in pages if p["file"] in mset}),
            "endpoints": sorted({c["path"] for c in mcalls}),
            "unmatched": sorted({c["path"] for c in mcalls if not c["route"]}),
            "route_files": route_files,
            "schemas": sorted(s for s in schemas if s in mset),
        }
    return dict(sorted(modules.items()))


# ---------- review tracking ----------

def shape(m: dict) -> dict:
    return {"apps": {d: a["kind"] for d, a in m["apps"].items()}, "modules": sorted(m["modules"]),
            "route_groups": sorted({r["group"] for r in m["routes"]}), "migration_dirs": m["migration_dirs"]}


def review_items(old: dict, new: dict) -> list[str]:
    items = []
    for d, kind in new["apps"].items():
        if d not in old["apps"]:
            items.append(f"new app `{d}` ({kind}): write its `<app>-rules` / `<app>-new-module` skills")
        elif old["apps"][d] != kind:
            items.append(f"app `{d}` changed kind {old['apps'][d]} → {kind}")
    items += [f"app `{d}` removed" for d in old["apps"] if d not in new["apps"]]
    items += [f"new module `{k}`" for k in new["modules"] if k not in old["modules"]]
    items += [f"module `{k}` gone" for k in old["modules"] if k not in new["modules"]]
    items += [f"new route group `{g}`" for g in new["route_groups"] if g not in old["route_groups"]]
    items += [f"new migration folder `{d}`" for d in new["migration_dirs"] if d not in old["migration_dirs"]]
    return items


# ---------- output ----------

def md_cell(s: str) -> str:
    return s.replace("|", "\\|")


def render_md(m: dict) -> str:
    q = "python3 .agents/skills/codebase-map/scripts/map_workspace.py . --module <name>"
    L = ["# Codebase map", "",
         f"> Generated by the `codebase-map` skill; do not edit by hand. Read this first, then query one module: `{q}`.",
         "> Visual version: `docs/codebase-map.html`. Full index: `docs/codebase-map.json`.", ""]
    if m["needs_review"]:
        L += [f"## Needs review ({len(m['needs_review'])})", "",
              "Shape changes since the stack skills were last updated. Run `agent-architect` refresh, then `--ack`.", ""]
        L += [f"- {i}" for i in m["needs_review"][:20]] + [""]
    L += ["## Apps", "", "| App | Path | Kind | Stack | Commands |", "|---|---|---|---|---|"]
    for d, a in m["apps"].items():
        cmds = ", ".join(f"`{k}`" for k in a["commands"]) or "-"
        L.append(f"| {md_cell(a['name'])} | `{d}` | {a['kind']} | {', '.join(a['stack']) or '-'} | {cmds} |")
    api = defaultdict(list)
    uses = defaultdict(list)
    for a, b, k in m["edges"]:
        (api if k == "calls API" else uses)[a].append(b)
    if m["edges"]:
        L += ["", "**Links**", ""]
        L += [f"- `{a}` calls API of " + ", ".join(f"`{b}`" for b in bs) for a, bs in api.items()]
        L += [f"- `{a}` uses " + ", ".join(f"`{b.split('/')[-1]}`" for b in bs) for a, bs in uses.items()]
    if m["warnings"]:
        L += ["", "**Warnings**", ""] + [f"- {w}" for w in m["warnings"]]
    L += ["", "## Top-level folders", "", " · ".join(f"`{n}/` {v['files']}" for n, v in m["folders"].items()) or "-", ""]
    L += ["## Layout (where things live)", ""]
    for d, a in m["apps"].items():
        if a["kind"] == "workspace":
            continue
        L.append(f"- **`{d}`** ({a['kind']}): " + ", ".join(f"`{k}` {n}" for k, n in a["layout"].items()))
    L += ["", f"## Modules ({len(m['modules'])})", "",
          "| Module | Apps | Files | Pages | Endpoints called | Backend route files | Schemas |", "|---|---|---|---|---|---|---|"]
    for k, mod in list(m["modules"].items())[:40]:
        apps_cell = ", ".join("`" + a + "`" for a in mod["apps"])
        unmatched_note = " (%d unmatched)" % len(mod["unmatched"]) if mod["unmatched"] else ""
        L.append(f"| `{k}` | {apps_cell} | {len(mod['files'])} | {len(mod['pages'])} | "
                 f"{len(mod['endpoints'])}{unmatched_note} | {len(mod['route_files'])} | {len(mod['schemas'])} |")
    unmatched = [c for c in m["calls"] if not c["route"]]
    L += ["", "## API links", "",
          f"{len(m['calls']) - len(unmatched)} of {len(m['calls'])} frontend calls matched a backend route; {len(m['routes'])} backend routes found."]
    if unmatched:
        L += ["Unmatched (missing endpoint, external API, router prefix, or a mock):", ""]
        L += [f"- `{c['path']}` in `{c['file']}`" for c in unmatched[:15]]
    L += ["", "## Data", "",
          "Migrations: " + (", ".join(f"`{d}`" for d in m["migration_dirs"]) or "none found"),
          f"Schema files: {len(m['schemas'])}" + (" (" + ", ".join(f"`{s}`" for s in m["schemas"][:12]) + (" …" if len(m["schemas"]) > 12 else "") + ")" if m["schemas"] else ""), ""]
    return "\n".join(L)


def mid(s: str) -> str:
    return "n" + re.sub(r"\W", "_", s)


def label(s: str) -> str:
    return re.sub(r'["<>{}\[\]()|]', " ", s).strip() or "-"


def render_html(m: dict, title: str) -> str:
    g = ["flowchart LR"]
    for d, a in m["apps"].items():
        g.append(f'  {mid(d)}["{label(a["name"])}<br/><small>{label(d)} · {a["kind"]}</small>"]')
    for a, b, k in m["edges"]:
        g.append(f"  {mid(a)} -->|{label(k)}| {mid(b)}")
    blocks = []
    ranked = sorted(m["modules"].items(), key=lambda kv: -len(kv[1]["files"]))[:12]
    for k, mod in ranked:
        f = ["flowchart LR"]
        for p in mod["pages"][:6]:
            f.append(f'  {mid("p" + p)}["page {label(p)}"]')
        for e in mod["endpoints"][:8]:
            f.append(f'  {mid("e" + e)}(["{label(e)}"])')
            for p in mod["pages"][:6]:
                f.append(f"  {mid('p' + p)} --> {mid('e' + e)}")
        for r in mod["route_files"][:6]:
            f.append(f'  {mid("r" + r)}["{label(Path(r).name)}"]')
        for c in [c for c in m["calls"] if c["path"] in mod["endpoints"][:8] and c["route"] in mod["route_files"][:6]]:
            f.append(f"  {mid('e' + c['path'])} --> {mid('r' + c['route'])}")
        for s in mod["schemas"][:6]:
            f.append(f'  {mid("s" + s)}[("{label(Path(s).name)}")]')
            for r in mod["route_files"][:6]:
                f.append(f"  {mid('r' + r)} -.-> {mid('s' + s)}")
        files = "".join(f"<li><code>{html.escape(x)}</code></li>" for x in mod["files"][:40])
        diagram = f'<pre class="mermaid">{html.escape(chr(10).join(dict.fromkeys(f)))}</pre>' if len(f) > 1 else ""
        blocks.append(f'<section class="card"><h3>{html.escape(k)}</h3><p class="muted">{len(mod["files"])} files · '
                      f'{len(mod["pages"])} pages · {len(mod["endpoints"])} endpoints · {len(mod["schemas"])} schemas</p>'
                      f'{diagram}<details><summary>Files</summary><ul>{files}</ul></details></section>')
    rows = "".join(f"<tr><td>{html.escape(a['name'])}</td><td><code>{html.escape(d)}</code></td><td>{a['kind']}</td>"
                   f"<td>{html.escape(', '.join(a['stack']))}</td><td>{a['files']}</td></tr>" for d, a in m["apps"].items())
    review = "".join(f"<li>{html.escape(i)}</li>" for i in m["needs_review"])
    review_html = f'<section class="card warn"><h2>Needs review</h2><ul>{review}</ul></section>' if review else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} map</title>
<style>
:root{{--bg:#fafaf9;--fg:#1c1917;--muted:#78716c;--card:#fff;--line:#e7e5e4;--warn:#fef3c7}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1c1917;--fg:#f5f5f4;--muted:#a8a29e;--card:#292524;--line:#44403c;--warn:#422006}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:24px 16px}}
h1{{margin:0 0 4px}} .muted{{color:var(--muted)}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin:16px 0;overflow-x:auto}}
.warn{{background:var(--warn)}} table{{border-collapse:collapse;width:100%}}
td,th{{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}} code{{font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,480px),1fr));gap:0 16px}}
</style></head><body><main>
<h1>{html.escape(title)}: codebase map</h1>
<p class="muted">{len(m['apps'])} apps · {len(m['modules'])} modules · {len(m['routes'])} backend routes · {len(m['calls'])} frontend API calls. Generated by the codebase-map skill.</p>
{review_html}
<section class="card"><h2>Apps</h2><pre class="mermaid">{html.escape(chr(10).join(g))}</pre>
<table><thead><tr><th>App</th><th>Path</th><th>Kind</th><th>Stack</th><th>Files</th></tr></thead><tbody>{rows}</tbody></table></section>
<h2>Modules: UI → API → DB</h2><div class="grid">{''.join(blocks)}</div>
</main>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad:true,theme:matchMedia('(prefers-color-scheme: dark)').matches?'dark':'default',securityLevel:'strict'}});</script>
</body></html>
"""


def build(root: Path) -> tuple[dict, dict[str, str]]:
    m = scan(root)
    old_path = root / f"{OUT}.json"
    old = json.loads(old_path.read_text()) if old_path.exists() else None
    m["shape"] = shape(m)
    m["needs_review"] = (old or {}).get("needs_review", [])
    if old and "shape" in old:
        m["needs_review"] = list(dict.fromkeys(m["needs_review"] + review_items(old["shape"], m["shape"])))
    outputs = {f"{OUT}.json": json.dumps(m, indent=1, sort_keys=True) + "\n",
               f"{OUT}.md": render_md(m) + "\n",
               f"{OUT}.html": render_html(m, root.name)}
    return m, outputs


def module_report(m: dict, name: str) -> str:
    key = module_key(name) or name.lower()
    mod = m["modules"].get(key)
    if not mod:
        near = [k for k in m["modules"] if key in k or k in key]
        return f"No module `{key}`. " + (f"Close: {', '.join(near)}" if near else f"Known: {', '.join(m['modules'])}")
    layers = defaultdict(list)
    route_files = set(mod["route_files"])
    for f in mod["files"]:
        low = f.lower()
        layer = ("test" if re.search(r"(\.|/)(test|spec)s?(\.|/)|/e2e/|__tests__", low) else
                 "backend route" if f in route_files else
                 "schema" if f in mod["schemas"] else
                 "migration" if MIGRATION_DIR_RE.search(str(Path(f).parent)) else
                 "page" if re.search(r"(^|/)(page|\+page)\.\w+$|/pages/", low) else
                 "hook" if "/hooks/" in low or Path(f).name.startswith("use") else
                 "api client" if re.search(r"-api\.|/api/|/services?/|client", low) else
                 "component" if "/components/" in low or f.endswith((".tsx", ".jsx", ".vue", ".svelte")) else "other")
        layers[layer].append(f)
    for r in mod["route_files"]:
        if r not in mod["files"]:
            layers["backend route"].append(r)
    order = ["page", "component", "hook", "api client", "backend route", "schema", "migration", "test", "other"]
    out = [f"# Module `{key}` ({', '.join(mod['apps'])})", ""]
    for layer in order:
        if layers[layer]:
            out += [f"## {layer} ({len(layers[layer])})"] + [f"- {f}" for f in sorted(layers[layer])] + [""]
    if mod["endpoints"]:
        out += ["## endpoints called"]
        for e in mod["endpoints"]:
            served = sorted({c["route"] for c in m["calls"] if c["path"] == e and c["route"]})
            out.append(f"- `{e}` → {', '.join(served) if served else 'NO backend match (missing, external, prefix, or mock)'}")
    return "\n".join(out)


HOOK_START, HOOK_END = "# >>> codebase-map >>>", "# <<< codebase-map <<<"


def install_hooks(root: Path) -> list[str]:
    script = Path(__file__).resolve()
    notes = []
    repos = find_repos(root)
    if root not in repos:
        notes.append(f"{root} is not a git repo: the map is refreshed but can only be committed if you `git init` the workspace root.")
    for repo in repos:
        hooks_path = subprocess.run(["git", "-C", str(repo), "config", "core.hooksPath"], capture_output=True, text=True).stdout.strip()
        git_dir = repo / ".git"
        if hooks_path or not git_dir.is_dir():
            notes.append(f"{repo}: uses {'core.hooksPath ' + hooks_path if hooks_path else 'a worktree/.git file'}; "
                         f"add `python3 {script} {root} --quiet` to its pre-commit / post-merge / post-checkout hooks yourself.")
            continue
        for name in ("pre-commit", "post-merge", "post-checkout"):
            block = [HOOK_START, f'python3 "{script}" "{root}" --quiet || true']
            # shortcut: pre-commit maps the working tree (incl. unstaged edits), not just the staged snapshot.
            if name == "pre-commit" and (root / OUT).parent.is_relative_to(repo):
                rel = os.path.relpath(root / OUT, repo)
                block.append(f'git -C "{repo}" add -- "{rel}.json" "{rel}.md" "{rel}.html" 2>/dev/null || true')
            block.append(HOOK_END)
            hook = git_dir / "hooks" / name
            hook.parent.mkdir(exist_ok=True)
            text = hook.read_text() if hook.exists() else "#!/bin/sh\n"
            text = re.sub(rf"\n?{re.escape(HOOK_START)}.*?{re.escape(HOOK_END)}\n?", "\n", text, flags=re.S).rstrip("\n")
            hook.write_text(text + "\n" + "\n".join(block) + "\n")
            hook.chmod(0o755)
        notes.append(f"{repo}: hooks installed (pre-commit, post-merge, post-checkout)")
    return notes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("workspace", nargs="?", default=".")
    ap.add_argument("--check", action="store_true", help="exit 1 if the map on disk is stale")
    ap.add_argument("--module", help="print one module's files, UI -> API -> DB")
    ap.add_argument("--ack", action="store_true", help="clear the Needs review list")
    ap.add_argument("--install-hooks", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    root = Path(a.workspace).resolve()

    if a.install_hooks:
        for n in install_hooks(root):
            print(n)
    m, outputs = build(root)
    if a.module:
        print(module_report(m, a.module))
        return 0
    if a.ack:
        m["needs_review"] = []
        outputs[f"{OUT}.json"] = json.dumps(m, indent=1, sort_keys=True) + "\n"
        outputs[f"{OUT}.md"] = render_md(m) + "\n"
        outputs[f"{OUT}.html"] = render_html(m, root.name)
    if a.check:
        stale = [p for p, text in outputs.items() if not (root / p).exists() or (root / p).read_text() != text]
        if stale and not a.quiet:
            print("codebase map is stale: " + ", ".join(stale) + f"\nrefresh: python3 {Path(__file__).resolve()} {root}")
        return 1 if stale else 0
    (root / "docs").mkdir(exist_ok=True)
    for p, text in outputs.items():
        target = root / p
        if not target.exists() or target.read_text() != text:
            target.write_text(text)
    if not a.quiet:
        print(f"codebase map: {len(m['apps'])} apps, {len(m['modules'])} modules, {len(m['routes'])} routes, "
              f"{len(m['calls'])} API calls → {root / OUT}.{{json,md,html}}"
              + (f"\n{len(m['needs_review'])} item(s) need review (see {OUT}.md)" if m["needs_review"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
