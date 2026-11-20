#!/usr/bin/env python3
"""Self-check for the codebase-map skill: python3 scripts/test_map_workspace.py"""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MAPPER = Path(__file__).resolve().parent.parent / "core/skills/codebase-map/scripts/map_workspace.py"


def run(ws: Path, *flags: str, check=True) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(MAPPER), str(ws), *flags], capture_output=True, text=True, check=check)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                          check=True, capture_output=True, text=True).stdout


def write(ws: Path, files: dict) -> None:
    for rel, text in files.items():
        p = ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if isinstance(text, str) else json.dumps(text))


with tempfile.TemporaryDirectory() as tmp:
    ws = Path(tmp) / "acme"
    write(ws, {
        ".gitignore": "frontend/\nbackend/\n",
        "docs/README.md": "# workspace",
        "infra/docker-compose.yml": "services: {}",
        "frontend/package.json": {"name": "web", "dependencies": {"next": "15", "react": "19"}, "scripts": {"dev": "next", "lint": "x", "typecheck": "x"}},
        "frontend/src/app/(portal)/members/page.tsx": "import { listMembers } from '@/lib/members-api'\nexport default function P(){}",
        "frontend/src/app/(portal)/members/view/page.tsx": "export default function V(){}",
        "frontend/src/app/layout.tsx": "export default function L(){}",
        "backend/apps/api/src/server.ts": "import f from 'fastify'\nimport z from 'zod'\nimport p from 'pino'\napp.listen()",
        "backend/apps/api/tsconfig.json": {"compilerOptions": {"paths": {"*": ["./types/*"]}}},
        "frontend/tsconfig.json": '// root\n{\n  /* block */\n  "compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["./src/*"], "*": ["./types/*"],},},\n}\n',
        "frontend/src/components/members/MemberFormModal.tsx": "import { b } from '@/lib/billing-api'\nimport React from 'react'\napi.get(`/api/v1/members/${id}`); axios.post('/api/v1/members/', d)",
        "frontend/src/lib/members-api.ts": "import { t } from './billing-api'\nfetch(`${API}/api/v1/members`); fetch('/api/v1/billing/invoices'); m.get('key')",
        "frontend/src/lib/members-api.test.ts": "test('x', () => {})",
        "frontend/src/lib/billing-api.test.tsx": "test('y', () => {})",
        "frontend/src/lib/billing-api.ts": "import { u } from '@/lib/members-api'\nexport const x = 1",
        "frontend/eslint.config.mjs": "export default []",
        "frontend/src/__mocks__/api.ts": "export const api = {}",
        "frontend/src/features/member-list/x.ts": "export const a = 1",
        "frontend/src/features/user-card/x.ts": "export const a = 1",
        "frontend/src/features/order-form/x.ts": "export const a = 1",
        ".prettierrc": "{}",
        "backend/worker/pyproject.toml": "[project]\nname = 'worker'\n[tool.ruff]\nline-length = 100\n",
        "backend/worker/tests/test_jobs.py": "def test_a(): pass",
        "backend/worker/tests/test_queue.py": "def test_b(): pass",
        "backend/worker/src/job_runner.py": "from .queue_client import x\nfrom . import retry_policy\nimport os\nx = 1",
        "backend/worker/src/jobs/__init__.py": "x = 1",
        "backend/worker/src/queue_client.py": "x = 2",
        "backend/worker/src/retry_policy.py": "from .queue_client import x\nfrom jobs import x\nx = 3",
        "backend/package.json": {"name": "backend", "private": True, "workspaces": ["apps/*", "packages/*"]},
        "backend/apps/api/package.json": {"name": "api", "dependencies": {"fastify": "5", "@acme/db": "*"}, "scripts": {"test": "vitest"}},
        "backend/apps/api/src/routes/members/index.ts": "app.get('/api/v1/members', h); app.get('/api/v1/members/:id', h); app.post('/api/v1/members', h)",
        "backend/packages/db/package.json": {"name": "@acme/db", "dependencies": {"drizzle-orm": "1"}},
        "backend/packages/db/src/schema/members.ts": "export const members = pgTable('members', {})",
        "backend/packages/db/drizzle/0001_members.sql": "create table members();",
    })
    for repo in (ws, ws / "frontend", ws / "backend"):
        git(repo, "init", "-q")
    write(ws, {"frontend/.husky/pre-commit": "npm test", "frontend/.commitlintrc.json": {}})
    git(ws / "frontend", "add", "-A")
    git(ws / "frontend", "commit", "-qm", "feat(web): init")
    for msg, f in (("fix: a", "a.md"), ("docs: b", "b.md")):
        write(ws, {f"frontend/{f}": msg})
        git(ws / "frontend", "add", f)
        git(ws / "frontend", "commit", "-qm", msg)  # backend stays uncommitted: current code must still be mapped

    start = time.time()
    print(run(ws).stdout.strip(), f"({time.time() - start:.2f}s)")
    m = json.loads((ws / "docs/codebase-map.json").read_text())
    kinds = {d: a["kind"] for d, a in m["apps"].items()}
    assert kinds == {"frontend": "frontend", "backend": "workspace", "backend/apps/api": "backend", "backend/packages/db": "library",
                     "backend/worker": "library"}, kinds
    assert ["frontend", "backend/apps/api", "calls API"] in m["edges"], m["edges"]
    assert ["backend/apps/api", "backend/packages/db", "uses"] in m["edges"], m["edges"]
    mod = m["modules"]["member"]
    assert mod["pages"] == ["/members", "/members/view"], mod["pages"]
    assert mod["route_files"] == ["backend/apps/api/src/routes/members/index.ts"], mod["route_files"]
    assert "backend/packages/db/src/schema/members.ts" in mod["schemas"], mod["schemas"]
    assert mod["unmatched"] == ["/api/v1/billing/invoices"], mod["unmatched"]
    assert "backend/packages/db/drizzle" in m["migration_dirs"]
    assert not any(c["path"] == "key" for c in m["calls"]), "non-URL .get() ignored"
    conv = m["conventions"]
    assert "backend" not in conv["apps"], conv
    repos = conv["repos"]
    assert repos["frontend"] == {"commits": {"style": "conventional", "types": ["docs", "feat", "fix"], "commitlint": ".commitlintrc.json"},
                                 "hooks": ["husky"]}, repos["frontend"]
    assert repos["."]["commits"]["style"] == "unknown" and repos["backend"]["commits"]["style"] == "unknown", repos
    fe = conv["apps"]["frontend"]
    assert fe["naming"] == {"files": {".ts": "kebab-case"}, "dirs": "kebab-case"}, fe["naming"]  # .tsx has 2 samples: omitted
    import importlib.util
    spec = importlib.util.spec_from_file_location("map_workspace", MAPPER)
    mw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mw)
    conv_s, free_s = ["feat: a", "fix(x): b", "docs!: c", "chore: d"], ["Update readme"]
    assert mw.commit_style(conv_s + free_s)["style"] == "conventional", "80% boundary passes"
    assert mw.commit_style(conv_s[:3] + free_s * 2)["style"] == "free-form"
    assert mw.case_of("APIClient") == "PascalCase" and mw.case_of("URLParser") == "PascalCase" and mw.case_of("ID") == "mixed"
    assert fe["tests"] == {"suffix": ".test", "layout": "colocated", "example": "frontend/src/lib/billing-api.test.tsx"}, fe["tests"]
    assert fe["lint"] == {"eslint": "frontend/eslint.config.mjs", "prettier": ".prettierrc", "typescript": "frontend/tsconfig.json"}, fe["lint"]
    wk = conv["apps"]["backend/worker"]
    assert wk["naming"]["files"] == {".py": "snake_case"}, wk["naming"]
    assert wk["tests"] == {"suffix": "test_*", "layout": "tests-dir", "example": "backend/worker/tests/test_jobs.py"}, wk["tests"]
    assert wk["lint"] == {"prettier": ".prettierrc", "ruff": "backend/worker/pyproject.toml"}, wk["lint"]
    ex = "frontend/src/app/(portal)/members/page.tsx"
    assert fe["imports"] == {"aliases": {"*": ["./types/*"], "@/*": ["./src/*"]}, "internal": "alias", "example": ex}, fe["imports"]
    assert wk["imports"] == {"internal": "relative", "example": "backend/worker/src/job_runner.py"}, wk["imports"]
    assert "page" in fe["modules"]["layers"], fe["modules"]
    assert mw.app_conventions(Path(tmp), "a", ["a/x.test.ts", "a/__tests__/b.ts", "a/__tests__/c.ts"], {})["tests"]["suffix"] == "mixed"
    assert conv["apps"]["backend/apps/api"]["imports"] == {"aliases": {"*": ["./types/*"]}}, "bare '*' alias must not capture every import"
    assert mw.py_tops({"src/jobs/__init__.py", "src/mod.py", "tests/t.py"}) == {"src", "jobs", "mod", "tests"}
    assert conv["apps"]["backend/apps/api"]["tests"] == {"suffix": "none"}
    assert "infra" in m["folders"] and "docs" in m["folders"]
    assert m["apps"]["frontend"]["entries"] == ["src/app/layout.tsx"], m["apps"]["frontend"]["entries"]
    assert m["apps"]["backend/apps/api"]["entries"] == ["src/server.ts"], m["apps"]["backend/apps/api"]["entries"]
    assert "```" not in (ws / "docs/codebase-map.md").read_text()[:0] and "| `member` |" in (ws / "docs/codebase-map.md").read_text()
    page = (ws / "docs/codebase-map.html").read_text()
    assert 'class="mermaid"' in page and 'class="hero"' in page and "src/server.ts" in page

    report = run(ws, "--module", "members").stdout
    for want in ("## page (2)", "## backend route", "## schema", "/api/v1/billing/invoices` → NO backend match"):
        assert want in report, (want, report)

    assert run(ws, "--check", check=False).returncode == 0, "fresh map is not stale"
    write(ws, {"frontend/src/components/billing/InvoiceList.tsx": "fetch('/api/v1/billing/invoices')",
               "frontend/src/components/billing/InvoiceRow.tsx": "export {}"})
    assert run(ws, "--check", check=False).returncode == 1, "new code makes the map stale"
    run(ws)
    m = json.loads((ws / "docs/codebase-map.json").read_text())
    assert "new module `billing`" in m["needs_review"], m["needs_review"]
    assert "## Needs review" in (ws / "docs/codebase-map.md").read_text()
    run(ws, "--ack")
    assert json.loads((ws / "docs/codebase-map.json").read_text())["needs_review"] == []

    # T-04: a flipped convention label is flagged once; maps saved before conventions existed raise nothing
    assert mw.commit_style(["WIP: a"] * 5)["style"] == "free-form", "WIP: is not a commit type"
    assert "## Conventions" in (ws / "docs/codebase-map.md").read_text()
    assert "- **`frontend`**: files `.ts` kebab-case" in (ws / "docs/codebase-map.md").read_text()
    def rename_tests(a, b):
        for t in sorted((ws / "frontend/src/lib").glob(f"*{a}*")):
            t.rename(t.with_name(t.name.replace(a, b)))

    rename_tests(".test.", ".spec.")
    run(ws)
    want = "app `frontend`: convention `tests.suffix` changed `.test` → `.spec`: update its `<app>-rules`"
    nr = json.loads((ws / "docs/codebase-map.json").read_text())["needs_review"]
    assert nr == [want], nr
    run(ws, "--ack")
    rename_tests(".spec.", ".test.")
    run(ws)
    run(ws, "--ack")
    jp = ws / "docs/codebase-map.json"
    old = json.loads(jp.read_text())
    del old["shape"]["conventions"]
    jp.write_text(json.dumps(old))
    rename_tests(".test.", ".spec.")
    run(ws)
    nr = json.loads(jp.read_text())["needs_review"]
    assert not any("convention" in i for i in nr), nr
    rename_tests(".spec.", ".test.")
    run(ws)
    run(ws, "--ack")

    (ws / "frontend/.husky").rename(ws / "frontend/.husky-off")
    run(ws)
    nr = json.loads(jp.read_text())["needs_review"]
    assert nr == ["repo `frontend`: convention `hooks` changed `husky` → `none`: update the `<app>-rules` of its apps"], nr
    run(ws, "--ack")
    (ws / "frontend/.husky-off").rename(ws / "frontend/.husky")
    run(ws)
    run(ws, "--ack")

    write(ws, {"docs/codebase-map.config.json": {"aliases": {"billing": "members"}}})
    run(ws)
    m = json.loads((ws / "docs/codebase-map.json").read_text())
    assert "billing" not in m["modules"], "alias folds billing into member"
    assert "frontend/src/components/billing/InvoiceRow.tsx" in m["modules"]["member"]["files"]
    assert "InvoiceRow.tsx" in run(ws, "--module", "billing").stdout, "--module resolves aliases"
    write(ws, {"docs/codebase-map.config.json": "{bad"})
    assert run(ws, check=False).returncode != 0, "bad config is rejected, not ignored"
    (ws / "docs/codebase-map.config.json").unlink()
    run(ws)
    run(ws, "--ack")

    print(run(ws, "--install-hooks", "--quiet").stdout.strip())
    root_hook = (ws / ".git/hooks/pre-commit").read_text()
    assert "git -C" in root_hook and "codebase-map" in root_hook, "root repo commits the map"
    assert "git -C" not in (ws / "frontend/.git/hooks/pre-commit").read_text(), "sub-repos only refresh"
    run(ws, "--install-hooks", "--quiet")
    run(ws)
    assert json.loads((ws / "docs/codebase-map.json").read_text())["conventions"]["repos"]["."]["hooks"] == [], "local hooks are ignored"
    assert (ws / ".git/hooks/pre-commit").read_text().count(">>> codebase-map >>>") == 1, "hooks are idempotent"

    # Test pre-commit-checks via map_workspace.py (T-08)
    write(ws, {"AGENTS.md": "| Fact | Value |\n|---|---|\n| Check commands (must pass before any commit) | `exit 1` |\n"})
    run(ws, "--pre-commit-checks", "--quiet")
    assert ">>> check-commands >>>" in (ws / ".git/hooks/pre-commit").read_text(), "check hook installed"
    assert "exit 1" in (ws / ".git/hooks/pre-commit").read_text()
    write(ws, {"dummy.txt": "failing commit"})
    git(ws, "add", "dummy.txt")
    commit_res = subprocess.run(["git", "-C", str(ws), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "fail"],
                                capture_output=True, text=True)
    assert commit_res.returncode != 0, "failing check commands block git commit"
    assert "Pre-commit check commands failed. Commit aborted." in commit_res.stderr

    # Now change check commands to pass
    write(ws, {"AGENTS.md": "| Fact | Value |\n|---|---|\n| Check commands (must pass before any commit) | `exit 0` |\n"})
    run(ws, "--install-hooks", "--quiet")
    assert "exit 0" in (ws / ".git/hooks/pre-commit").read_text()
    git(ws, "commit", "-qm", "pass")

    write(ws, {"frontend/src/components/ui/button.tsx": "x", "frontend/src/components/ui/button-group.tsx": "x",
               "frontend/src/app/staff/page.tsx": "x", "frontend/src/lib/staff-api.ts": "const BASE = apiUrl('/api/v1/staff');\nhttp.get<Staff[]>(`${BASE}/${id}`)"})
    git(ws, "add", ".gitignore", "infra", "docs/README.md")
    git(ws, "commit", "-qm", "workspace")
    committed = git(ws, "show", "HEAD:docs/codebase-map.json")
    assert '"staff"' in committed, "pre-commit refreshed the map and committed it with the code"
    assert '"button"' not in committed, "UI building blocks are not feature modules"
    assert '"/api/v1/staff/${id}"' in committed, "path constants resolve inside template calls"

    write(ws, {"docs/codebase-map.config.json": {"exclude": ["infra"], "ignore_repos": ["frontend"]}})
    notes = run(ws, "--install-hooks").stdout
    assert "frontend: ignored (ignore_repos); removed codebase-map from 3 hook(s)" in notes, notes
    assert ">>> codebase-map" not in (ws / "frontend/.git/hooks/pre-commit").read_text()
    m = json.loads((ws / "docs/codebase-map.json").read_text())
    assert "infra" not in m["folders"] and "frontend" not in m["apps"], "excluded paths and ignored repos are not mapped"

print("codebase-map self-check: OK")
