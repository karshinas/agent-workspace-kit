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
import fnmatch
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
PY_GO_TEST_RE = re.compile(r"(^|/)test_[^/]+\.py$|_test\.(py|go)$")  # conventions only; scan keeps using TEST_RE
TEST_DIRS = {"tests", "test", "__tests__", "e2e", "spec", "specs"}
LINT_FILES = {"eslint": (".eslintrc*", "eslint.config.*"), "prettier": (".prettierrc*", "prettier.config.*"),
              "biome": ("biome.json", "biome.jsonc"), "typescript": ("tsconfig.json",), "editorconfig": (".editorconfig",),
              "stylelint": (".stylelintrc*", "stylelint.config.*"), "ruff": ("ruff.toml", ".ruff.toml"), "flake8": (".flake8",),
              "mypy": ("mypy.ini", ".mypy.ini"), "pylint": (".pylintrc", "pylintrc"), "golangci-lint": (".golangci.[yjt]*",)}
PYPROJECT_TOOL_RE = re.compile(r"^\[tool\.(ruff|black|isort|mypy|pylint)\b", re.M)
RAW_API_RE = re.compile(r"""[`'"](/api/[^`'"\s?]*)""")
JS_ROUTE_RE = re.compile(r"""\.(get|post|put|patch|delete|all)\(\s*[`'"](/[^`'"]*)[`'"]""")
JS_URL_RE = re.compile(r"""\burl:\s*[`'"](/[^`'"]*)[`'"]""")
PY_ROUTE_RE = re.compile(r"""@\w+\.(get|post|put|patch|delete|route|api_route)\(\s*['"]([^'"]*)['"]""")
DJANGO_RE = re.compile(r"""\bpath\(\s*['"]([^'"]*)['"]""")
GO_ROUTE_RE = re.compile(r"""\.(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|HandleFunc|Handle)\(\s*"(/[^"]*)\"""")
SCHEMA_RE = re.compile(r"(^|/)(schema|schemas|models|entities|entity)(/|\.|$)|\.prisma$|[./_-]schema\.\w+$|\.(model|entity)\.\w+$")
MIGRATION_DIR_RE = re.compile(r"(^|/)(migrations|drizzle|alembic/versions)$")
ENTRY_RE = re.compile(r"^(src/)?(main|index|server|app)\.(ts|js|mjs|cjs|py)$|^(src/)?app/layout\.(t|j)sx$|^(src/)?pages/_app\.(t|j)sx$"
                      r"|^(src/)?(main|App)\.(t|j)sx$|^manage\.py$|^(cmd/[^/]+/)?main\.go$|^(src/)?[\w-]+/(main|__main__)\.py$")
CONFIG = "docs/codebase-map.config.json"  # project-owned: {"aliases": {"old-name": "module"}, "ignore": ["name"]}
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


def rel_path(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix() if p != root else "."


def project_repos(root: Path, cfg: dict) -> list[Path]:
    return [r for r in find_repos(root) if rel_path(root, r) not in cfg["ignore_repos"]]


def list_files(root: Path, cfg: dict) -> list[str]:
    files, repos = set(), project_repos(root, cfg)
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
            dirnames[:] = [n for n in dirnames if n not in SKIP_DIRS and (d / n) not in repos]
            files.update((d / n).relative_to(root).as_posix() for n in filenames)
    excluded = tuple(cfg["exclude"])
    return sorted(f for f in files if not skipped(f) and not any(f == e or f.startswith(e + "/") for e in excluded))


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


CASES = (("kebab-case", r"[a-z0-9]+(-[a-z0-9]+)+"), ("snake_case", r"[a-z0-9]+(_[a-z0-9]+)+"),
         ("camelCase", r"[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*"), ("PascalCase", r"[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*"))


def case_of(stem: str) -> str | None:
    """Naming case of a file/dir stem; None for names that say nothing (single lowercase word, [param], dunder-only)."""
    stem = stem.strip("_")
    if not stem or stem.startswith(("(", "[", "+", "@", ".")) or re.fullmatch(r"[a-z0-9]+", stem):
        return None
    return next((c for c, p in CASES if re.fullmatch(p, stem)), "mixed")


def dominant(labels: list[str], need: int = 1) -> str | None:
    if len(labels) < need:
        return None
    top, n = Counter(labels).most_common(1)[0]
    return top if n * 10 >= len(labels) * 6 else "mixed"


def app_conventions(root: Path, d: str, app_files: list[str], by_dir: dict) -> dict:
    inners = [(f, rel_in(d, f)) for f in app_files]
    stems = defaultdict(list)
    for f, i in inners:
        ext = Path(i).suffix
        if ext in SOURCE_EXT and (c := case_of(Path(i).name.split(".")[0])):
            stems[ext].append(c)
    files = {e: c for e, ls in sorted(stems.items()) if (c := dominant(ls, 3))}
    dir_set = {p for _, i in inners for p in i.split("/")[:-1] if p not in SKIP_DIRS and not p.startswith("_")}
    dirs = dominant([c for p in sorted(dir_set) if (c := case_of(p))], 3)
    naming = {"files": files, **({"dirs": dirs} if dirs else {})}

    tests = sorted((f, i) for f, i in inners if Path(i).suffix in SOURCE_EXT and (TEST_RE.search(i) or PY_GO_TEST_RE.search(i))
                                           and not re.search(r"(^|/)(fixtures?|__mocks__|test-support)/", i))
    if tests:
        def suffix(i):
            n = Path(i).name
            return (".test" if ".test." in n else ".spec" if ".spec." in n else "test_*" if n.startswith("test_")
                    else "*_test" if re.search(r"_test\.\w+$", n) else None)
        tests = {"suffix": dominant([suffix(i) or "mixed" for _, i in tests]),
                 "layout": dominant(["tests-dir" if TEST_DIRS & set(i.split("/")[:-1]) else "colocated" for _, i in tests]),
                 "example": tests[0][0]}
    else:
        tests = {"suffix": "none"}

    lint = {}
    chain = [d]
    while chain[-1] != ".":
        chain.append(os.path.dirname(chain[-1]) or ".")
    for dd in chain:  # nearest dir wins; config file beats manifest key within a dir
        names = by_dir.get(dd, [])
        for tool, pats in LINT_FILES.items():
            hit = next((n for n in names if any(fnmatch.fnmatchcase(n, p) for p in pats)), None)
            if hit and tool not in lint:
                lint[tool] = hit if dd == "." else f"{dd}/{hit}"
        for man, found in (("package.json", lambda t: [k for k, v in (("prettier", "prettier"), ("eslint", "eslintConfig")) if v in json_or_empty(t)]),
                           ("pyproject.toml", lambda t: sorted(set(PYPROJECT_TOOL_RE.findall(t))))):
            if man in names:
                path = man if dd == "." else f"{dd}/{man}"
                for tool in found(read(root, path)):
                    lint.setdefault(tool, path)
    return {"naming": naming, "tests": tests, "lint": dict(sorted(lint.items()))}


JSONC_RE = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/|,(?=\s*[}\]])', re.S)
JS_IMPORT_RE = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)["']([^"'\n]+)["']""")
PY_IMPORT_RE = re.compile(r"^[ \t]*(?:from[ \t]+(\.*)([\w.]*)[ \t]+import\b|import[ \t]+([\w.]+))", re.M)
LAYER_ORDER = ["page", "component", "hook", "api client", "backend route", "schema", "migration", "test"]


def path_aliases(root: Path, d: str) -> dict:
    # shortcut: tsconfig "extends" is not followed, follow it if base-config monorepos show up
    for name in ("tsconfig.json", "jsconfig.json"):
        p = root / d / name
        if p.is_file():
            # two passes: a comment between a trailing comma and its bracket hides the comma from the first
            text = p.read_text(errors="ignore")
            for _ in range(2):
                text = JSONC_RE.sub(lambda m: m.group(0) if m.group(0)[0] == '"' else "", text)
            try:
                paths = json.loads(text)["compilerOptions"]["paths"]
                return dict(sorted(paths.items())) if isinstance(paths, dict) else {}
            except (ValueError, KeyError, TypeError):
                return {}
    return {}


def py_tops(inner_files) -> set:
    return {s.removesuffix(".py") for i in inner_files for s in i.split("/")[:2 if i.startswith("src/") else 1]}  # src/ layout: its children are top-level modules


def import_labels(text: str, ext: str, prefixes: tuple, tops: set) -> list[str]:
    # shortcut: regex scan counts imports inside comments/strings and reads only the first name of `import a, b`, upgrade to ast/tokenizer if counts look wrong
    if ext == ".py":
        return ["relative" if dots else "absolute" for dots, mod, bare in PY_IMPORT_RE.findall(text)
                if dots or (mod or bare).split(".")[0] in tops]
    return [("alias" if prefixes and s.startswith(prefixes) else "relative" if s.startswith(("./", "../")) else "")
            for s in JS_IMPORT_RE.findall(text)]


def json_or_empty(text: str) -> dict:
    try:
        v = json.loads(text)
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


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
    info = {"name": Path(d).name if d != "." else root.name, "deps": set(), "scripts": {}, "workspaces": False, "py": "", "go": "", "entries": []}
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
        bins = data.get("bin")
        info["entries"] = [v for v in [data.get("main"), data.get("module")] + (list(bins.values()) if isinstance(bins, dict) else [bins])
                           if isinstance(v, str)]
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


def load_config(root: Path) -> dict:
    p = root / CONFIG
    if not p.exists():
        return {"aliases": {}, "ignore": [], "exclude": [], "ignore_repos": []}
    try:
        cfg = json.loads(p.read_text())
        aliases, ignore = cfg.get("aliases", {}), cfg.get("ignore", [])
        exclude, ignore_repos = cfg.get("exclude", []), cfg.get("ignore_repos", [])
        assert isinstance(aliases, dict) and all(isinstance(x, list) for x in (ignore, exclude, ignore_repos))
    except (ValueError, AssertionError, AttributeError):
        sys.exit(f"{CONFIG}: expected {{\"aliases\": {{\"name\": \"module\"}}, \"ignore\": [\"name\"], "
                 f"\"exclude\": [\"path\"], \"ignore_repos\": [\"path or .\"]}}")
    return {"aliases": {module_key(k) or k: module_key(v) or v for k, v in aliases.items()},
            "ignore": [module_key(i) or i for i in ignore],
            "exclude": [e.strip("/") for e in exclude], "ignore_repos": [r.strip("/") or "." for r in ignore_repos]}


def scan(root: Path, cfg: dict) -> dict:
    files = list_files(root, cfg)
    manifest_dirs = sorted({str(Path(f).parent).replace("\\", "/") for f in files if Path(f).name in MANIFESTS})
    app_dirs = [d for d in manifest_dirs if not any(p in SKIP_DIRS for p in d.split("/"))]
    by_app = defaultdict(list)
    loose = []
    for f in files:
        o = owner(f, app_dirs)
        (by_app[o] if o else loose).append(f)

    apps, routes, calls, schemas, migration_dirs = {}, [], [], [], set()
    aliases, imports = {}, defaultdict(list)
    for d in app_dirs:
        info = load_manifest(root, d)
        has_children = any(o != d and (d == "." or o.startswith(d + "/")) for o in app_dirs)
        kind, stack = classify(info, has_children, by_app[d], root)
        layout = Counter()
        pages = []
        inner_files = {rel_in(d, f) for f in by_app[d]}
        aliases[d] = path_aliases(root, d)
        prefixes = tuple(p for k in aliases[d] if (p := k.rstrip("*")))  # "*" alone would match every specifier
        tops = py_tops(inner_files)
        entries = sorted({e.removeprefix("./") for e in info["entries"]} & inner_files | {i for i in inner_files if ENTRY_RE.search(i)})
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
            imports[d] += [(lab, f) for lab in import_labels(text, Path(f).suffix, prefixes, tops) if lab]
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
                   "layout": dict(sorted(layout.most_common(12))), "entries": entries[:6], "pages": sorted(pages, key=lambda p: p["route"]),
                   "package": info["name"], "deps": sorted(info["deps"])}

    by_name = defaultdict(list)
    for d, a in apps.items():
        by_name[a["package"]].append(d)
    warnings = [f"package `{n}` exists in {len(ds)} places: " + ", ".join(f"`{d}`" for d in ds)
                for n, ds in sorted(by_name.items()) if len(ds) > 1]

    def nearest(dep: str, d: str) -> str:
        return max(by_name[dep], key=lambda c: len(os.path.commonpath([c, d]) if d != "." and c != "." else ""))

    by_dir = defaultdict(list)
    for f in files:
        by_dir[os.path.dirname(f) or "."].append(os.path.basename(f))
    conventions = {d: app_conventions(root, d, by_app[d], by_dir) for d, a in apps.items() if a["kind"] != "workspace"}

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

    modules = merge_modules(build_modules(files, apps, pages_all(apps), calls, routes, schemas), cfg)
    for d, conv in conventions.items():
        imp = {"aliases": aliases[d]} if aliases[d] else {}
        if (internal := dominant([lab for lab, _ in imports[d]], 3)):
            imp["internal"] = internal
            if internal != "mixed":
                imp["example"] = min(f for lab, f in imports[d] if lab == internal)
        mods = {k: {layer_of(f, m) for f in {*m["files"], *m["route_files"]} if owner(f, list(apps)) == d} - {"other"}
                for k, m in modules.items() if d in m["apps"]}
        if imp:
            conv["imports"] = imp
        if mods:
            conv["modules"] = {"layers": [l for l in LAYER_ORDER if 2 * sum(l in v for v in mods.values()) >= len(mods)],
                               "example": min(mods, key=lambda k: (-len(mods[k]), k))}
    top = Counter(f.split("/")[0] for f in files if "/" in f)
    folders = {name: {"files": n, "apps": sorted(d for d in apps if d.split("/")[0] == name)} for name, n in sorted(top.items())}
    return {
        "apps": apps, "folders": folders, "edges": sorted([list(e) for e in edges]),
        "routes": sorted(routes, key=lambda r: (r["path"], r["method"], r["file"])),
        "calls": sorted(calls, key=lambda c: (c["path"], c["file"])),
        "schemas": sorted(set(schemas)), "migration_dirs": sorted(migration_dirs),
        "conventions": {"apps": conventions, "repos": {rel_path(root, r): repo_conventions(r) for r in project_repos(root, cfg)}},
        "modules": modules, "loose_files": len(loose), "warnings": warnings,
    }


def commit_style(subjects: list[str]) -> dict:
    hits = [m.group(1) for s in subjects if (m := re.match(r"([a-z]+)(?:\([^)]*\))?!?: ", s))]
    if not subjects:
        return {"style": "unknown"}
    return {"style": "conventional", "types": sorted(set(hits))} if 5 * len(hits) >= 4 * len(subjects) else {"style": "free-form"}


def repo_conventions(repo: Path) -> dict:
    # shortcut: reads HEAD, so --check goes stale after a commit that changes style/types until the next MAP; accepted (03 §5)
    out = subprocess.run(["git", "-C", str(repo), "log", "--no-merges", "--format=%s", "-50", "HEAD"], capture_output=True, text=True)
    commits = commit_style(out.stdout.splitlines() if not out.returncode else [])
    commits["commitlint"] = next((p.name for p in sorted(p for p in [*repo.glob("commitlint.config.*"), *repo.glob(".commitlintrc*")] if p.is_file())), None)
    try:
        pkg = json.loads((repo / "package.json").read_text())
    except (OSError, ValueError):
        pkg = {}
    hooks = {"husky": (repo / ".husky").is_dir(), "pre-commit": (repo / ".pre-commit-config.yaml").exists(),
             "lefthook": any((repo / n).exists() for n in ("lefthook.yml", "lefthook.yaml", ".lefthook.yml"))}
    keys = {k for k in ("husky", "simple-git-hooks", "lint-staged") if isinstance(pkg, dict) and k in pkg}
    return {"commits": commits, "hooks": sorted(keys | {k for k, v in hooks.items() if v})}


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


def merge_modules(modules: dict, cfg: dict) -> dict:
    """Apply the project's naming: fold aliases into their module, drop ignored names."""
    out = {}
    for key, mod in modules.items():
        target = cfg["aliases"].get(key, key)
        if target in cfg["ignore"]:
            continue
        if target in out:
            out[target] = {f: sorted(set(out[target][f]) | set(mod[f])) for f in mod}
        else:
            out[target] = mod
    return dict(sorted(out.items()))


# ---------- review tracking ----------

def conv_shape(v):
    """Labels only: no examples or commit types; lint and aliases reduced to sorted names."""
    if not isinstance(v, dict):
        return v
    return {k: sorted(x) if k in ("lint", "aliases") else conv_shape(x) for k, x in v.items() if k not in ("example", "types")}


def conv_flat(v, p="") -> dict:
    if not isinstance(v, dict):
        return {p: v}
    return {k2: x for k, s in v.items() for k2, x in conv_flat(s, f"{p}[{k}]" if k.startswith(".") else f"{p}.{k}" if p else k).items()}


def conv_val(v) -> str:
    return ", ".join(map(str, v)) if isinstance(v, list) and v else "none" if v in (None, []) else str(v)


def conv_items(old: dict, new: dict) -> list[str]:
    items = []
    for kind, word, tail in (("apps", "app", "its `<app>-rules`"), ("repos", "repo", "the `<app>-rules` of its apps")):
        for d in sorted(set(old.get(kind, {})) & set(new.get(kind, {}))):
            a, b = conv_flat(old[kind][d]), conv_flat(new[kind][d])
            items += [f"{word} `{d}`: convention `{k}` changed `{conv_val(a.get(k))}` → `{conv_val(b.get(k))}`: update {tail}"
                      for k in sorted(a.keys() | b.keys()) if conv_val(a.get(k)) != conv_val(b.get(k))]
    return items


def shape(m: dict) -> dict:
    return {"conventions": conv_shape(m["conventions"]), "apps": {d: a["kind"] for d, a in m["apps"].items()}, "modules": sorted(m["modules"]),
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
    if "conventions" in old and "conventions" in new:  # maps saved before conventions have no tree: skip (avoids KeyError and an upgrade flood)
        items += conv_items(old["conventions"], new["conventions"])
    return items


# ---------- output ----------

def md_cell(s: str) -> str:
    return s.replace("|", "\\|")


def conv_md_app(c: dict) -> list[str]:
    n, t, i, mod = c.get("naming", {}), c.get("tests", {}), c.get("imports", {}), c.get("modules", {})
    files = ", ".join(f"`{e}` {v}" for e, v in n.get("files", {}).items())
    ex = f" (`{t['example'].rsplit('/', 1)[-1]}`)" if "example" in t else ""
    imp = " ".join(x for x in (i.get("internal"), "(" + ", ".join(f"`{a}`" for a in i["aliases"]) + ")" if i.get("aliases") else "") if x)
    parts = [files and f"files {files}", n.get("dirs") and f"dirs {n['dirs']}",
             t and f"tests {t['suffix']}" + (f" {t['layout']}" if "layout" in t else "") + ex, imp and f"imports {imp}",
             c.get("lint") and "lint " + ", ".join(c["lint"]), mod.get("layers") and "modules " + " → ".join(mod["layers"])]
    return [md_cell(p) for p in parts if p]


def conv_md_repo(c: dict) -> list[str]:
    cm = c["commits"]
    return [md_cell(p) for p in (f"commits {cm['style']}" + (f" ({', '.join(cm['types'])})" if cm.get("types") else ""),
                                 f"commitlint {cm['commitlint'] or 'none'}", "hooks " + (", ".join(c["hooks"]) or "none"))]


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
        entry = f" · entry: {', '.join(f'`{e}`' for e in a['entries'])}" if a["entries"] else ""
        L.append(f"- **`{d}`** ({a['kind']}): " + ", ".join(f"`{k}` {n}" for k, n in a["layout"].items()) + entry)
    L += ["", "## Conventions", ""]
    for d, c in m["conventions"]["apps"].items():
        if (parts := conv_md_app(c)):
            L.append(f"- **`{d}`**: " + " · ".join(parts))
    for d, c in m["conventions"]["repos"].items():
        L.append(f"- repo **`{d}`**: " + " · ".join(conv_md_repo(c)))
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


CSS = """
:root{--bg:#f6f7fb;--card:#fff;--ink:#1d2433;--muted:#6b7385;--line:#e6e8ef;--brand:#4f46e5;--brand-soft:#eef0ff;
--ok:#16a34a;--warn:#d97706;--no:#dc2626;--r:14px;--shadow:0 1px 2px rgba(16,24,40,.06),0 4px 12px rgba(16,24,40,.05)}
*{box-sizing:border-box} html{scroll-behavior:smooth}
body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
a{color:var(--brand);text-decoration:none} .wrap{max-width:1180px;margin:0 auto;padding:0 20px}
nav{position:sticky;top:0;z-index:10;background:rgba(255,255,255,.92);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
nav .wrap{display:flex;gap:4px;overflow-x:auto;padding:10px 20px}
nav a{white-space:nowrap;padding:6px 12px;border-radius:999px;color:var(--muted);font-weight:500;font-size:14px}
nav a:hover{background:var(--brand-soft);color:var(--brand)}
.hero{background:linear-gradient(135deg,#4f46e5,#7c3aed 60%,#db2777);color:#fff;padding:48px 0 36px}
.hero h1{margin:0 0 6px;font-size:34px;letter-spacing:-.02em} .hero .tag{font-size:19px;opacity:.95;max-width:760px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.chip{background:rgba(255,255,255,.18);padding:5px 12px;border-radius:999px;font-size:13px;font-weight:500}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin-top:26px}
.stat{background:rgba(255,255,255,.14);border-radius:var(--r);padding:14px 16px}
.stat b{display:block;font-size:28px;line-height:1.1} .stat span{font-size:13px;opacity:.9}
section{padding:40px 0 8px} h2{font-size:24px;margin:0 0 4px;letter-spacing:-.01em} .sub{color:var(--muted);margin:0 0 20px}
h3{margin:0 0 8px;font-size:17px} .grid{display:grid;gap:16px} .g2{grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:18px;box-shadow:var(--shadow);overflow-x:auto}
.id{display:inline-block;font:600 11px/1 ui-monospace,monospace;color:var(--brand);background:var(--brand-soft);padding:4px 7px;border-radius:6px}
.pill{display:inline-block;font-size:12px;background:#f1f3f8;border-radius:999px;padding:2px 9px;margin:2px 3px 2px 0}
.kv{font-size:13px;margin:4px 0} .kv b{color:var(--muted);font-weight:600}
.rule{border-left:4px solid var(--warn)} .parked{background:#fffbeb;border:1px dashed #f59e0b} .parked li{margin:4px 0}
details{margin-top:12px} summary{cursor:pointer;color:var(--brand);font-weight:500;font-size:14px}
.mermaid{background:#fff;border-radius:10px;padding:10px;text-align:center}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:var(--r);overflow:hidden;border:1px solid var(--line)}
th,td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;font-size:14px;vertical-align:top}
th{background:#f8f9fc;font-size:13px;color:var(--muted)} code{font-size:12.5px}
footer{color:var(--muted);font-size:13px;text-align:center;padding:40px 0}
@media print{nav{display:none} .card{break-inside:avoid}}
"""
KIND_ICON = {"frontend": "🖥️", "backend": "⚙️", "library": "📦", "workspace": "🗂️"}


def module_flow(m: dict, mod: dict) -> list[str]:
    f = ["flowchart LR"]
    for p in mod["pages"][:6]:
        f.append(f'  {mid("p" + p)}["🖥️ {label(p)}"]')
    for e in mod["endpoints"][:8]:
        f.append(f'  {mid("e" + e)}(["{label(e)}"])')
        f += [f"  {mid('p' + p)} --> {mid('e' + e)}" for p in mod["pages"][:6]]
    for r in mod["route_files"][:6]:
        f.append(f'  {mid("r" + r)}["⚙️ {label(Path(r).parent.name + "/" + Path(r).name)}"]')
    for c in m["calls"]:
        if c["path"] in mod["endpoints"][:8] and c["route"] in mod["route_files"][:6]:
            f.append(f"  {mid('e' + c['path'])} --> {mid('r' + c['route'])}")
    for sch in mod["schemas"][:6]:
        f.append(f'  {mid("s" + sch)}[("🗄️ {label(Path(sch).name)}")]')
        f += [f"  {mid('r' + r)} -.-> {mid('s' + sch)}" for r in mod["route_files"][:6]]
    return list(dict.fromkeys(f))


def render_html(m: dict, title: str) -> str:
    e = html.escape
    g = ["flowchart LR"]
    for d, a in m["apps"].items():
        g.append(f'  {mid(d)}["{KIND_ICON[a["kind"]]} {label(a["name"])}<br/><small>{label(d)}</small>"]')
    g += [f"  {mid(a)} -->|{label(k)}| {mid(b)}" for a, b, k in m["edges"]]
    real = {d: a for d, a in m["apps"].items() if a["kind"] != "workspace"}
    stacks = sorted({s for a in real.values() for s in a["stack"]})
    unmatched = [c for c in m["calls"] if not c["route"]]
    matched_pct = round(100 * (len(m["calls"]) - len(unmatched)) / len(m["calls"])) if m["calls"] else 0

    rows = "".join(
        f"<tr><td>{KIND_ICON[a['kind']]} <b>{e(a['name'])}</b><br><code>{e(d)}</code></td><td>{a['kind']}</td>"
        f"<td>{''.join(f'<span class=pill>{e(s)}</span>' for s in a['stack']) or '-'}</td>"
        f"<td>{'<br>'.join(f'<code>{e(x)}</code>' for x in a['entries']) or '-'}</td>"
        f"<td>{' '.join(f'<span class=id>{e(k)}</span>' for k in a['commands']) or '-'}</td><td>{a['files']}</td></tr>"
        for d, a in m["apps"].items())
    cards = []
    for k, mod in sorted(m["modules"].items(), key=lambda kv: -len(kv[1]["files"]))[:16]:
        flow = module_flow(m, mod)
        diagram = f'<pre class="mermaid">{e(chr(10).join(flow))}</pre>' if len(flow) > 1 else ""
        files = "".join(f"<li><code>{e(x)}</code></li>" for x in mod["files"][:60])
        cards.append(
            f'<div class="card"><h3>📦 {e(k)}</h3>'
            f'<div class="kv"><b>Apps:</b> {" ".join(f"<span class=pill>{e(a)}</span>" for a in mod["apps"])}</div>'
            f'<div class="kv"><b>{len(mod["files"])}</b> files · <b>{len(mod["pages"])}</b> pages · '
            f'<b>{len(mod["endpoints"])}</b> endpoints · <b>{len(mod["schemas"])}</b> schemas</div>'
            f'{diagram}<details><summary>Files</summary><ul>{files}</ul></details></div>')
    rest = sorted(set(m["modules"]) - {k for k, _ in sorted(m["modules"].items(), key=lambda kv: -len(kv[1]["files"]))[:16]})
    rest_html = f'<p class="sub">Also: {" ".join(f"<span class=pill>{e(k)}</span>" for k in rest)}</p>' if rest else ""
    gaps = "".join(f"<tr><td><code>{e(c['path'])}</code></td><td><code>{e(c['file'])}</code></td></tr>" for c in unmatched[:60])
    review = "".join(f"<li>{e(i)}</li>" for i in m["needs_review"])
    warns = "".join(f"<li>{e(w)}</li>" for w in m["warnings"])
    alerts = ""
    if review:
        alerts += f'<div class="card parked"><h3>🔔 Needs review</h3><ul>{review}</ul><p class="sub">Run <code>agent-architect --refresh</code>, then <code>--ack</code>.</p></div>'
    if warns:
        alerts += f'<div class="card rule" style="margin-top:16px"><h3>⚠️ Warnings</h3><ul>{warns}</ul></div>'
    data = "".join(f"<li><code>{e(x)}</code></li>" for x in m["migration_dirs"]) or "<li>none found</li>"
    schemas = "".join(f"<li><code>{e(x)}</code></li>" for x in m["schemas"][:80])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}: Codebase Map</title>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"></script>
<style>{CSS}</style></head><body>
<header class="hero"><div class="wrap">
<h1>🗺️ {e(title)}</h1><div class="tag">Codebase map: what lives where, and how each screen reaches the API and the database.</div>
<div class="chips">{''.join(f'<span class="chip">{e(s)}</span>' for s in stacks)}<span class="chip">🤖 generated by codebase-map</span></div>
<div class="stats">
<div class="stat"><b>{len(real)}</b><span>🧩 Apps</span></div><div class="stat"><b>{len(m['modules'])}</b><span>📦 Modules</span></div>
<div class="stat"><b>{sum(len(a['pages']) for a in real.values())}</b><span>🖥️ Pages</span></div>
<div class="stat"><b>{len(m['routes'])}</b><span>⚙️ API routes</span></div>
<div class="stat"><b>{matched_pct}%</b><span>🔗 UI calls linked</span></div></div>
</div></header>
<nav><div class="wrap"><a href="#apps">🧩 Apps</a><a href="#modules">📦 Modules</a><a href="#gaps">🔌 API gaps</a><a href="#data">🗄️ Data</a></div></nav>
<main class="wrap">
{f'<section>{alerts}</section>' if alerts else ''}
<section id="apps"><h2>🧩 Apps</h2><p class="sub">Each box is an app or package; arrows are API calls and package dependencies.</p>
<div class="card"><pre class="mermaid">{e(chr(10).join(g))}</pre></div><div style="height:16px"></div>
<table><thead><tr><th>App</th><th>Kind</th><th>Stack</th><th>Entry points</th><th>Commands</th><th>Files</th></tr></thead><tbody>{rows}</tbody></table></section>
<section id="modules"><h2>📦 Modules: UI → API → DB</h2><p class="sub">Screens → endpoints they call → backend route files → schemas. Largest modules first.</p>
<div class="grid g2">{''.join(cards)}</div>{rest_html}</section>
<section id="gaps"><h2>🔌 API gaps</h2><p class="sub">{len(m['calls']) - len(unmatched)} of {len(m['calls'])} UI calls reach a scanned backend route. Unmatched = missing endpoint, external API, catch-all handler or mock.</p>
{f'<table><thead><tr><th>Call</th><th>From</th></tr></thead><tbody>{gaps}</tbody></table>' if gaps else '<div class="card">✅ Every UI call has a backend route.</div>'}</section>
<section id="data"><h2>🗄️ Data</h2><div class="grid g2"><div class="card"><h3>Migration folders</h3><ul>{data}</ul></div>
<div class="card"><h3>Schema files ({len(m['schemas'])})</h3><ul>{schemas or '<li>none found</li>'}</ul></div></div></section>
</main><footer>Generated by the codebase-map skill · refresh: <code>map_workspace.py .</code></footer>
<script>mermaid.initialize({{startOnLoad:true,securityLevel:'strict',flowchart:{{useMaxWidth:true}}}});</script>
</body></html>
"""


def build(root: Path) -> tuple[dict, dict[str, str]]:
    cfg = load_config(root)
    m = scan(root, cfg)
    m["aliases"] = cfg["aliases"]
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


def layer_of(f: str, mod: dict) -> str:
    low = f.lower()
    return ("test" if re.search(r"(\.|/)(test|spec)s?(\.|/)|/e2e/|__tests__", low) else
            "backend route" if f in mod["route_files"] else
            "schema" if f in mod["schemas"] else
            "migration" if MIGRATION_DIR_RE.search(str(Path(f).parent)) else
            "page" if re.search(r"(^|/)(page|\+page)\.\w+$|/pages/", low) else
            "hook" if "/hooks/" in low or Path(f).name.startswith("use") else
            "api client" if re.search(r"-api\.|/api/|/services?/|client", low) else
            "component" if "/components/" in low or f.endswith((".tsx", ".jsx", ".vue", ".svelte")) else "other")


def module_report(m: dict, name: str) -> str:
    key = module_key(name) or name.lower()
    key = m.get("aliases", {}).get(key, key)
    mod = m["modules"].get(key)
    if not mod:
        near = [k for k in m["modules"] if key in k or k in key]
        return f"No module `{key}`. " + (f"Close: {', '.join(near)}" if near else f"Known: {', '.join(m['modules'])}")
    layers = defaultdict(list)
    for f in mod["files"]:
        layer = layer_of(f, mod)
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
CHECK_HOOK_START, CHECK_HOOK_END = "# >>> check-commands >>>", "# <<< check-commands <<<"


def extract_check_commands(root: Path) -> str | None:
    """Extract check commands from AGENTS.md Project facts."""
    agents_md = root / "AGENTS.md"
    if not agents_md.is_file():
        return None
    try:
        text = agents_md.read_text()
    except OSError:
        return None
    m = re.search(r"\|\s*Check commands[^|]*\|\s*`?([^`|\n]+)`?\s*\|", text)
    if not m:
        return None
    val = m.group(1).strip()
    if val and val not in ("_fill in_", "none", "-", "undefined"):
        return val
    return None


def install_hooks(root: Path, cfg: dict, pre_commit_checks: bool = False) -> list[str]:
    script = Path(__file__).resolve()
    notes = []
    default_check_cmd = extract_check_commands(root)

    for repo in set(find_repos(root)) - set(project_repos(root, cfg)):
        removed = 0
        for name in ("pre-commit", "post-merge", "post-checkout"):
            hook = repo / ".git" / "hooks" / name
            if hook.is_file() and (HOOK_START in (text := hook.read_text()) or CHECK_HOOK_START in text):
                text = re.sub(rf"\n?{re.escape(HOOK_START)}.*?{re.escape(HOOK_END)}\n?", "\n", text, flags=re.S)
                text = re.sub(rf"\n?{re.escape(CHECK_HOOK_START)}.*?{re.escape(CHECK_HOOK_END)}\n?", "\n", text, flags=re.S)
                hook.write_text(text)
                removed += 1
        notes.append(f"{repo}: ignored (ignore_repos)" + (f"; removed codebase-map from {removed} hook(s)" if removed else ""))
    repos = project_repos(root, cfg)
    if root not in repos:
        notes.append(f"{root} has no project git repo of its own: the map is refreshed locally; to commit it, `git init` a workspace repo there.")
    for repo in repos:
        hooks_path = subprocess.run(["git", "-C", str(repo), "config", "core.hooksPath"], capture_output=True, text=True).stdout.strip()
        git_dir = repo / ".git"
        if hooks_path or not git_dir.is_dir():
            notes.append(f"{repo}: uses {'core.hooksPath ' + hooks_path if hooks_path else 'a worktree/.git file'}; "
                         f"add `python3 {script} {root} --quiet` to its pre-commit / post-merge / post-checkout hooks yourself.")
            continue
        repo_had_checks = False
        for name in ("pre-commit", "post-merge", "post-checkout"):
            block = [HOOK_START, f'python3 "{script}" "{root}" --quiet || true']
            # shortcut: pre-commit maps the working tree (incl. unstaged edits), not just the staged snapshot.
            if name == "pre-commit" and (root / OUT).parent.is_relative_to(repo):
                rel = os.path.relpath(root / OUT, repo)
                block.append(f'git -C "{repo}" add -- "{rel}.json" "{rel}.md" "{rel}.html" 2>/dev/null || true')
            block.append(HOOK_END)
            hook = git_dir / "hooks" / name
            try:
                hook.parent.mkdir(exist_ok=True)
                text = hook.read_text() if hook.exists() else "#!/bin/sh\n"
                has_existing_checks = CHECK_HOOK_START in text
                check_block = []
                if name == "pre-commit" and (pre_commit_checks or has_existing_checks) and default_check_cmd:
                    repo_had_checks = True
                    check_block = [
                        CHECK_HOOK_START,
                        'echo "Running pre-commit check commands..."',
                        f'(cd "{root}" && {default_check_cmd}) || {{\n    echo "Pre-commit check commands failed. Commit aborted." >&2\n    exit 1\n}}',
                        CHECK_HOOK_END,
                    ]
                text = re.sub(rf"\n?{re.escape(HOOK_START)}.*?{re.escape(HOOK_END)}\n?", "\n", text, flags=re.S)
                text = re.sub(rf"\n?{re.escape(CHECK_HOOK_START)}.*?{re.escape(CHECK_HOOK_END)}\n?", "\n", text, flags=re.S).rstrip("\n")
                full_block = block
                if name == "pre-commit" and check_block:
                    full_block = block + check_block
                hook.write_text(text + "\n" + "\n".join(full_block) + "\n")
                hook.chmod(0o755)
            except OSError as e:
                notes.append(f"{repo}: hook {name} could not be written ({e})")
                continue
        detail = f" (pre-commit checks: {default_check_cmd})" if repo_had_checks else ""
        notes.append(f"{repo}: hooks installed (pre-commit, post-merge, post-checkout){detail}")
    return notes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("workspace", nargs="?", default=".")
    ap.add_argument("--check", action="store_true", help="exit 1 if the map on disk is stale")
    ap.add_argument("--module", help="print one module's files, UI -> API -> DB")
    ap.add_argument("--ack", action="store_true", help="clear the Needs review list")
    ap.add_argument("--install-hooks", action="store_true")
    ap.add_argument("--pre-commit-checks", action="store_true", help="install git pre-commit hook running Check commands from AGENTS.md")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    root = Path(a.workspace).resolve()

    if a.install_hooks or a.pre_commit_checks:
        for n in install_hooks(root, load_config(root), pre_commit_checks=a.pre_commit_checks):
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
