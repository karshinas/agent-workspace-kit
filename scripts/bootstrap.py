#!/usr/bin/env python3
"""agent-workspace-kit bootstrapper.

Usage: agentkit [target=.] [--update] [--skip jira,figma,ui]
       (one-time: ln -s "$PWD/scripts/bootstrap.py" ~/.local/bin/agentkit)

Installs kit skills into <target>/.agents/skills (mirrored as real copies in .claude/skills), the
roles.json failover matrix, Herdr templates, governance files and the skill inventory,
then maps the workspace (docs/codebase-map.*) and installs the git hooks that keep the map fresh.
Project-owned files are never overwritten; --update refreshes kit skills and templates only.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
CORE_SKILLS = KIT_ROOT / "core" / "skills"
CORE_TEMPLATES = KIT_ROOT / "core" / "templates"
CORE_CONFIG = KIT_ROOT / "core" / "config"
HERDR_TEMPLATES_DIR = Path.home() / ".config" / "herdr-core" / "templates"
# Skills the kit used to ship; flagged on --update so the project can delete its old copies.
RETIRED_SKILLS = {
    "plan-first-development": "design-driven-development",
    "ticket-driven-development": "design-driven-development",
}
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")
# Optional skill groups; "ui" is skipped automatically when the map finds no frontend.
SKIP_GROUPS = {
    "jira": {"jira-setup", "jira-ticket", "jira-work", "jira-test"},
    "figma": {"figma-setup"},
    "ui": {"verify-ui", "frontend-ui-engineering", "browser-testing-with-devtools"},
}
MAPPER = Path(".agents/skills/codebase-map/scripts/map_workspace.py")


def detect_stack(target: Path) -> dict:
    stack = {"languages": [], "frameworks": [], "databases": [], "testing": [],
             "monorepo": False, "package_manager": None, "scripts": {}}
    pkg_json = target / "package.json"
    if pkg_json.exists():
        stack["languages"].append("typescript/javascript")
        try:
            data = json.loads(pkg_json.read_text())
        except (OSError, ValueError):
            data = {}
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        for dep, kind, name in [
            ("next", "frameworks", "nextjs"), ("react", "frameworks", "react"),
            ("fastify", "frameworks", "fastify"), ("express", "frameworks", "express"),
            ("@nestjs/core", "frameworks", "nestjs"), ("drizzle-orm", "databases", "drizzle"),
            ("prisma", "databases", "prisma"), ("@prisma/client", "databases", "prisma"),
            ("@playwright/test", "testing", "playwright"), ("vitest", "testing", "vitest"),
            ("jest", "testing", "jest"),
        ]:
            if dep in deps and name not in stack[kind]:
                stack[kind].append(name)
        stack["scripts"] = data.get("scripts", {})
    for lock, pm in [("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"),
                     ("package-lock.json", "npm")]:
        if (target / lock).exists():
            stack["package_manager"] = pm
            break
    if stack["package_manager"] is None and pkg_json.exists():
        stack["package_manager"] = "npm"
    stack["monorepo"] = any((target / f).exists() for f in ("pnpm-workspace.yaml", "turbo.json", "nx.json", "lerna.json"))
    if (target / "pyproject.toml").exists() or (target / "requirements.txt").exists():
        stack["languages"].append("python")
    if (target / "go.mod").exists():
        stack["languages"].append("go")
    if (target / "Cargo.toml").exists():
        stack["languages"].append("rust")
    return stack


def detect_base_branch(target: Path) -> str | None:
    try:
        ref = subprocess.run(["git", "-C", str(target), "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return ref.removeprefix("origin/") or None


OWNER = {"frontend": "frontend developer", "backend": "backend developer",
         "library": "shared: run every consumer's checks"}


def project_facts(target: Path, stack: dict, apps: dict) -> dict:
    pm = stack["package_manager"]
    run = {"npm": "npm run", "pnpm": "pnpm", "yarn": "yarn", "bun": "bun run"}.get(pm, "")
    checks = [f"{run} {s}" for s in ("lint", "format:check", "typecheck", "test") if s in stack["scripts"]]
    fill = "_fill in_"
    real = {d: a for d, a in apps.items() if a["kind"] != "workspace"}
    rows = [f"| `{d}/` | {a['kind']} | {', '.join(a['stack']) or '-'} | {OWNER[a['kind']]} |" for d, a in real.items()]
    return {
        "{{BASE_BRANCH}}": detect_base_branch(target) or fill,
        "{{PACKAGE_MANAGER}}": pm or fill,
        "{{APPS}}": ", ".join(f"{d} ({a['kind']})" for d, a in real.items()) or ".",
        "{{CHECKS}}": " && ".join(checks) or fill,
        "{{OWNERSHIP}}": "\n".join(rows) or "| `./` | - | - | developer |",
    }


def map_workspace(target: Path) -> dict:
    """Write docs/codebase-map.* and install the refresh hooks; returns the apps found."""
    out = subprocess.run([sys.executable, str(target / MAPPER), str(target), "--install-hooks"],
                         capture_output=True, text=True)
    for line in (out.stdout + out.stderr).strip().splitlines():
        print(f"      {line}")
    try:
        return json.loads((target / "docs" / "codebase-map.json").read_text())["apps"]
    except (OSError, ValueError, KeyError):
        return {}


def install_tree(src: Path, dest: Path, update: bool) -> str:
    if dest.is_symlink() or dest.is_file():
        if not update:
            return "kept"
        dest.unlink()
    elif dest.exists():
        if not update:
            return "kept"
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=IGNORE)
    return "installed"


def mirror_claude_skills(agents_skills: Path, claude_skills: Path) -> None:
    """.agents/skills is the source (Codex, Antigravity); Claude Code gets real copies, since it can
    miss symlinked skills in /skills and in its suggestions. Every run re-mirrors, so edit .agents/skills."""
    for skill in sorted(p for p in agents_skills.iterdir() if p.is_dir()):
        dest = claude_skills / skill.name
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(skill, dest, ignore=IGNORE)


def frontmatter_problem(skill: Path) -> str | None:
    """Catches what makes engines silently drop a skill: no frontmatter, a name that isn't the folder
    name, no description, or an unquoted ': ' (invalid YAML). shortcut: not a full YAML parser."""
    try:
        text = (skill / "SKILL.md").read_text()
    except OSError:
        return "no SKILL.md"
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return "no --- frontmatter --- block"
    fields = dict(re.findall(r"^(\w[\w-]*):[ \t]*(.*)$", m.group(1), re.M))
    if fields.get("name", "").strip("'\" ") != skill.name:
        return f"name is '{fields.get('name')}', must be '{skill.name}'"
    desc = fields.get("description", "")
    if not desc.strip("'\" "):
        return "empty description"
    if desc[:1] not in "'\"|>" and ": " in desc:
        return "unquoted ': ' in description (invalid YAML); quote it or reword"
    return None


def available_engines(roles: dict) -> set[str]:
    """Return configured engines whose CLI binary can be found on PATH."""
    return {name for name, config in roles.get("engines", {}).items()
            if config.get("bin") and shutil.which(config["bin"])}


def template_command(role: str, roles: dict, installed: set[str]) -> str | None:
    """Build a Herdr command for a role using its first available engine."""
    role_config = roles.get("roles", {}).get(role)
    if not role_config:
        return None
    chain = role_config.get("chain", [])
    # If no supported CLI is installed, retain a usable template command by
    # falling back to the first configured engine in the role's chain.
    choice = next((item for item in chain if item.get("engine") in installed), None)
    if choice is None and chain:
        choice = chain[0]
    if choice is None:
        return None
    engine_name = choice.get("engine")
    engine = roles.get("engines", {}).get(engine_name, {})
    binary = engine.get("bin")
    if not binary:
        return None
    command = [binary, *engine.get("base_flags", [])]
    model = choice.get("model")
    if model and engine.get("model_flag"):
        command.extend([engine["model_flag"], model])
    effort = role_config.get("effort")
    if effort and engine.get("effort_flag"):
        command.extend([engine["effort_flag"], effort])
    return shlex.join(command)


def resolve_roles_summary(roles: dict, installed: set[str]) -> list[str]:
    """Format human-readable role engine, model, and effort resolution lines."""
    lines = []
    for role, cfg in roles.get("roles", {}).items():
        chain = cfg.get("chain", [])
        if not chain:
            continue
        choice = next((c for c in chain if c.get("engine") in installed), None) or chain[0]
        is_fb = choice != chain[0]
        engine_name = choice.get("engine", "-")
        model_name = choice.get("model", "-")
        effort = cfg.get("effort", "-")
        orig = chain[0].get("engine", "-")
        fb = f" [fallback from {orig}]" if is_fb else ""
        lines.append(f"{role:<15} → {engine_name} ({model_name} · effort: {effort}){fb}")
    return lines


def configure_roles(roles: dict, input_fn=input, print_fn=print) -> dict:
    """Interactively choose each role's preferred engine and model."""
    engines = roles.get("engines", {})
    if not engines:
        print_fn("      No engines are configured; keeping roles.json unchanged.")
        return roles

    engine_names = list(engines)
    for role, config in roles.get("roles", {}).items():
        chain = config.get("chain", [])
        if not chain:
            continue
        current_engine = chain[0].get("engine")
        default_engine = current_engine if current_engine in engines else engine_names[0]
        print_fn(f"\nConfigure {role} (current: {current_engine or '-'} / {chain[0].get('model', '-')})")
        for index, name in enumerate(engine_names, 1):
            print_fn(f"  {index}. {name} ({engines[name].get('bin', 'no CLI')})")
        raw_engine = input_fn(f"Engine [{engine_names.index(default_engine) + 1}]: ").strip()
        selected_engine = default_engine
        if raw_engine:
            try:
                selected_engine = engine_names[int(raw_engine) - 1]
            except (ValueError, IndexError):
                if raw_engine in engines:
                    selected_engine = raw_engine
                else:
                    print_fn(f"  Unknown engine; keeping {default_engine}.")

        models = list(dict.fromkeys(
            item.get("model") for role_config in roles.get("roles", {}).values()
            for item in role_config.get("chain", [])
            if item.get("engine") == selected_engine and item.get("model")
        ))
        existing = next((item.get("model") for item in chain if item.get("engine") == selected_engine), None)
        default_model = existing or (models[0] if models else "")
        if models:
            print_fn("  Models: " + ", ".join(f"{i}. {model}" for i, model in enumerate(models, 1)))
        prompt = f"Model [{default_model}]: " if default_model else "Model: "
        raw_model = input_fn(prompt).strip()
        selected_model = default_model
        if raw_model:
            try:
                selected_model = models[int(raw_model) - 1]
            except (ValueError, IndexError):
                selected_model = raw_model

        remaining = [item for item in chain if item.get("engine") != selected_engine]
        config["chain"] = [{"engine": selected_engine, "model": selected_model}, *remaining]
    return roles


def install_templates(update: bool, roles: dict | None = None) -> int:
    try:
        HERDR_TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"      WARNING: could not write templates to {HERDR_TEMPLATES_DIR}: {e}")
        return 0
    if roles is None:
        try:
            roles = json.loads((CORE_CONFIG / "roles.json").read_text())
        except (OSError, ValueError):
            roles = {}
    installed = available_engines(roles)
    count = 0
    for t in CORE_TEMPLATES.glob("*.md"):
        dest = HERDR_TEMPLATES_DIR / t.name
        if update or not dest.exists():
            content = t.read_text()
            command = template_command(t.stem, roles, installed)
            if command:
                content = re.sub(r"(?m)^command:.*$", f"command: {command}", content, count=1)
            dest.write_text(content)
            count += 1
    return count


def configure_claude_permissions(claude_dir: Path) -> None:
    """Ensure Claude Code auto-allows Herdr CLI commands without permission prompts."""
    settings_file = claude_dir / "settings.json"
    data = {}
    if settings_file.exists():
        try:
            data = json.loads(settings_file.read_text())
        except (OSError, ValueError):
            data = {}
    perms = data.setdefault("permissions", {})
    allow = set(perms.get("allow", []))
    allow.update(["Bash(hc *)", "Bash(hc)"])
    perms["allow"] = sorted(allow)
    settings_file.write_text(json.dumps(data, indent=2) + "\n")


def bootstrap(target: Path, update: bool, skip: set[str], configure: bool = False) -> None:
    if not target.is_dir():
        sys.exit(f"Error: target directory '{target}' does not exist.")
    print(f"\nagent-workspace-kit → {target}{'  (update)' if update else ''}\n")

    stack = detect_stack(target)
    print("[1/7] Stack")
    for key in ("languages", "frameworks", "databases", "testing"):
        print(f"      {key:<11}: {', '.join(stack[key]) or '-'}")
    print(f"      {'monorepo':<11}: {'yes' if stack['monorepo'] else 'no'} · package manager: {stack['package_manager'] or '-'}")

    roles_path = target / ".agents" / "roles.json"
    roles_source = ".agents/roles.json" if roles_path.exists() else "core/config/roles.json"
    try:
        template_roles = json.loads(roles_path.read_text()) if roles_path.exists() else json.loads((CORE_CONFIG / "roles.json").read_text())
    except (OSError, ValueError):
        template_roles = {}
    if not configure and sys.stdin.isatty() and not update and not roles_path.exists():
        try:
            ans = input("Configure preferred CLI engines & models per role? [y/N]: ").strip().lower()
            if ans in ("y", "yes"):
                configure = True
        except (EOFError, KeyboardInterrupt):
            pass

    if configure:
        template_roles = configure_roles(template_roles)
        roles_path.parent.mkdir(parents=True, exist_ok=True)
        roles_path.write_text(json.dumps(template_roles, indent=2) + "\n")
        roles_source = ".agents/roles.json (configured)"
    installed = available_engines(template_roles)
    count = install_templates(update, template_roles)
    print(f"[2/7] Engines & Herdr templates (from {roles_source})")
    print(f"      detected on PATH : {', '.join(sorted(installed)) or 'none'}")
    print("      role resolution  :")
    for line in resolve_roles_summary(template_roles, installed):
        print(f"        {line}")
    print(f"      templates        : {count} written to {HERDR_TEMPLATES_DIR}")

    agents_skills = target / ".agents" / "skills"
    claude_skills = target / ".claude" / "skills"
    agents_skills.mkdir(parents=True, exist_ok=True)
    claude_skills.mkdir(parents=True, exist_ok=True)
    install_tree(CORE_SKILLS / "codebase-map", agents_skills / "codebase-map", update)
    print("[3/7] Codebase map")
    apps = map_workspace(target)
    if not any(a["kind"] == "frontend" for a in apps.values()):
        skip = skip | {"ui"}
    skipped = set().union(*(SKIP_GROUPS[g] for g in skip))

    results = {"installed": 0, "kept": 0}
    for skill in sorted(p for p in CORE_SKILLS.iterdir() if p.is_dir() and p.name not in skipped):
        results[install_tree(skill, agents_skills / skill.name, update)] += 1
    mirror_claude_skills(agents_skills, claude_skills)
    configure_claude_permissions(target / ".claude")
    print(f"[4/7] Skills: {results['installed']} installed, {results['kept']} already present "
          f"(.agents/skills for Codex/Antigravity, copied to .claude/skills for Claude)"
          + (f"; skipped {', '.join(sorted(skip))}: {', '.join(sorted(skipped))}" if skipped else ""))
    for skill in sorted(p for p in agents_skills.iterdir() if p.is_dir()):
        if (problem := frontmatter_problem(skill)):
            print(f"      WARNING: .agents/skills/{skill.name} will not load: {problem}")
    if update:
        for old, new in RETIRED_SKILLS.items():
            if (agents_skills / old).exists() or (claude_skills / old).exists():
                print(f"      retired: '{old}' is now part of '{new}'; delete .agents/skills/{old} and .claude/skills/{old}")

    roles = target / ".agents" / "roles.json"
    state = "kept (project-owned)" if roles.exists() else "created"
    if state == "created":
        shutil.copy2(CORE_CONFIG / "roles.json", roles)

    hooks_file = target / ".agents" / "hooks.json"
    hook_scripts_dir = target / ".agents" / "scripts"
    hook_scripts_dir.mkdir(parents=True, exist_ok=True)
    hook_script = hook_scripts_dir / "herdr_hook.py"
    shutil.copy2(CORE_CONFIG / "herdr_hook.py", hook_script)
    hook_script.chmod(0o755)
    hook_state = "kept (project-owned)" if hooks_file.exists() else "created"
    if hook_state == "created":
        shutil.copy2(CORE_CONFIG / "hooks.json", hooks_file)

    print(f"[5/7] Failover matrix: .agents/roles.json {state} · hooks: {hook_state}")

    facts = project_facts(target, stack, apps)
    for fname in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
        dest = target / fname
        if dest.exists():
            print(f"[6/7] {fname}: kept (project-owned)")
            continue
        text = (CORE_CONFIG / f"{fname}.template").read_text()
        for key, value in facts.items():
            text = text.replace(key, value)
        dest.write_text(text)
        print(f"[6/7] {fname}: created")

    inventory = target / "docs" / "SKILL_INVENTORY.md"
    inventory.parent.mkdir(exist_ok=True)
    if inventory.exists():
        print("[7/7] docs/SKILL_INVENTORY.md: kept (compare with the kit copy after --update)")
    else:
        shutil.copy2(CORE_CONFIG / "SKILL_INVENTORY.md", inventory)
        print("[7/7] docs/SKILL_INVENTORY.md: created")

    print("\nNext: fill in the `_fill in_` Project facts in AGENTS.md (or run the agent-architect skill),")
    print("then start with:")
    print('  Terminal   :  hc run --name pm pm "<task>"')
    print('  Agent chat :  /pm "<task>"\n')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("target", nargs="?", default=".", help="project or workspace folder (default: current)")
    parser.add_argument("--update", action="store_true", help="refresh kit skills and Herdr templates in place")
    parser.add_argument("--configure", action="store_true", help="interactively choose preferred engine and model for each role")
    parser.add_argument("--skip", default="", help="comma list of optional groups: " + ",".join(SKIP_GROUPS))
    args = parser.parse_args()
    skip = {g for g in args.skip.split(",") if g}
    if skip - SKIP_GROUPS.keys():
        parser.error(f"unknown --skip group(s): {', '.join(sorted(skip - SKIP_GROUPS.keys()))}")
    bootstrap(Path(args.target).resolve(), args.update, skip, args.configure)
