#!/usr/bin/env python3
"""Self-check for bootstrap.py: python3 scripts/test_bootstrap.py"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BOOTSTRAP = Path(__file__).resolve().parent / "bootstrap.py"


def run(target: Path, home: Path, *flags: str, input_text: str = "") -> str:
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run([sys.executable, str(BOOTSTRAP), str(target), *flags],
                          env=env, capture_output=True, text=True, input=input_text, check=True).stdout


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    home, origin, proj = tmp / "home", tmp / "origin", tmp / "proj"
    home.mkdir()
    origin.mkdir()
    git(origin, "init", "-q", "-b", "develop")
    git(origin, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
    subprocess.run(["git", "clone", "-q", str(origin), str(proj)], check=True)
    (proj / "package.json").write_text(json.dumps({"scripts": {"lint": "x", "test": "x"}, "dependencies": {"next": "1"}}))
    (proj / "pnpm-lock.yaml").write_text("")

    run(proj, home)
    agents_md = (proj / "AGENTS.md").read_text()
    assert "`develop`" in agents_md, "base branch from origin/HEAD"
    assert "pnpm lint && pnpm test" in agents_md, "check commands from package.json"
    assert "{{" not in agents_md, "placeholders filled"
    claude_copy = proj / ".claude" / "skills" / "interview-me"
    assert claude_copy.is_dir() and not claude_copy.is_symlink() and (claude_copy / "SKILL.md").exists(), "real copies for Claude"
    assert sorted(x.name for x in (proj / ".claude" / "skills").iterdir()) == sorted(x.name for x in (proj / ".agents" / "skills").iterdir())
    assert not list(proj.rglob("__pycache__")), "no pycache copied"
    assert (home / ".config" / "herdr-core" / "templates" / "pm.md").exists(), "herdr templates"
    pm_template = (home / ".config" / "herdr-core" / "templates" / "pm.md").read_text()
    assert "command: " in pm_template and not pm_template.startswith("command: None"), "herdr template command dynamically resolved"
    assert all((proj / "docs" / f"codebase-map.{e}").exists() for e in ("json", "md", "html")), "map written"
    assert "codebase-map" in (proj / ".git" / "hooks" / "pre-commit").read_text(), "refresh hook installed"
    assert "| `./` | frontend | nextjs |" in agents_md, "Ownership from the map"
    assert (proj / ".agents" / "skills" / "verify-ui").exists(), "UI skills kept when there is a frontend"
    assert (proj / ".agents" / "hooks.json").exists(), "hooks.json installed"
    assert (proj / ".agents" / "scripts" / "herdr_hook.py").is_file() and os.access(proj / ".agents" / "scripts" / "herdr_hook.py", os.X_OK), "herdr_hook executable"
    assert "Bash(hc *)" in (proj / ".claude" / "settings.json").read_text(), "claude settings allow hc"

    configure_input = "3\n1\n" + "\n" * 12
    configured_out = run(proj, home, "--configure", input_text=configure_input)
    configured_roles = json.loads((proj / ".agents" / "roles.json").read_text())
    assert configured_roles["roles"]["pm"]["chain"][0] == {
        "engine": "codex", "model": "gpt-6.2-astra"
    }, "--configure promotes selected engine and model for a role"
    assert configured_roles["roles"]["pm"]["chain"][1]["engine"] == "claude", "--configure preserves failover chain"
    assert "Engine [1]:" in configured_out and "Model [" in configured_out, "--configure prompts for engine and model"

    api = tmp / "api"  # backend-only, not a git repo
    (api / "src" / "routes").mkdir(parents=True)
    (api / "package.json").write_text(json.dumps({"dependencies": {"fastify": "5"}}))
    out = run(api, home, "--skip", "jira")
    assert not (api / ".agents" / "skills" / "verify-ui").exists(), "UI skills auto-skipped without a frontend"
    assert not (api / ".agents" / "skills" / "jira-work").exists(), "--skip jira"
    assert (api / ".agents" / "skills" / "codebase-map").exists() and "no project git repo" in out

    skill = proj / ".agents" / "skills" / "review" / "SKILL.md"
    skill.write_text("local edit")
    (proj / "AGENTS.md").write_text("project-owned")
    run(proj, home)
    assert skill.read_text() == "local edit", "plain re-run keeps existing skills"
    run(proj, home, "--update")
    assert skill.read_text() != "local edit", "--update refreshes kit skills"
    assert (proj / "AGENTS.md").read_text() == "project-owned", "--update never touches project files"

    tier2 = proj / ".agents" / "skills" / "web-rules"
    tier2.mkdir()
    (tier2 / "SKILL.md").write_text("---\nname: web-rules\ndescription: Rules: bad yaml\n---\n")
    out = run(proj, home)
    assert (proj / ".claude" / "skills" / "web-rules" / "SKILL.md").exists(), "project skills mirrored to Claude"
    assert "web-rules will not load: unquoted" in out, "bad frontmatter is reported"

    (proj / ".agents" / "skills" / "plan-first-development").mkdir()
    assert "retired: 'plan-first-development'" in run(proj, home, "--update"), "retired skills flagged"

sys.path.insert(0, str(BOOTSTRAP.parent))
from bootstrap import CORE_SKILLS, frontmatter_problem  # noqa: E402
bad = {p.name: frontmatter_problem(p) for p in CORE_SKILLS.iterdir() if p.is_dir() and frontmatter_problem(p)}
assert not bad, bad

print("bootstrap self-check: OK")
