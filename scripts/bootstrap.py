#!/usr/bin/env python3
"""agent-workspace-kit bootstrapper.

Usage: agentkit [target=.] [--update] [--configure] [--preset PRESET] [--install-pre-commit-checks] [--skip jira,figma,ui]
       agentkit configure [target=.] [--preset PRESET]
       agentkit failover <worker-name> [--target=.]
       agentkit rotate <worker-name> [--task TASK] [--dry-run]
       agentkit watch <worker-name>
       agentkit supervise <task> --lead <name> --pm <terminal> [--brief "<lead brief>"] [--target .] [--dry-run]
       agentkit check-quality <task> [--target .] [--json]
       agentkit persist-steering <task> --text "<message>" [--from <sender>] [--target .]
       agentkit sidecars <task> [--target .]
       agentkit doctor
       (one-time: ln -s "$PWD/scripts/bootstrap.py" ~/.local/bin/agentkit)

Installs kit skills into <target>/.agents/skills (mirrored as real copies in .claude/skills), the
roles.json failover matrix, Herdr templates, governance files and the skill inventory,
then maps the workspace (docs/codebase-map.*) and installs the git hooks that keep the map fresh.
Project-owned files are never overwritten; --update refreshes kit skills and templates, and also appends
missing built-in roles and engines to .agents/roles.json without changing existing ones.
"""

from __future__ import annotations

import argparse
import json
import os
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
CORE_REFERENCES = KIT_ROOT / "core" / "references"
HERDR_TEMPLATES_DIR = Path.home() / ".config" / "herdr-core" / "templates"
# Skills the kit used to ship; cleaned on --update so projects don't keep obsolete copies.
RETIRED_SKILLS = {
    "design-driven-development": "multi-agent-feature-development",
    "plan-first-development": "multi-agent-feature-development",
    "ticket-driven-development": "multi-agent-feature-development",
    "module-code-review": "review-driven-optimization",
    "daily-standup": "status-update",
    "jira-ticket": "user-stories",
    "module-codebase-inventory": "codebase-map",
    "review": "code-review-and-quality",
    "implement": "incremental-implementation",
    "check-migrations": "migration-numbering",
}
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")
# Optional skill groups; "ui" is skipped automatically when the map finds no frontend.
SKIP_GROUPS = {
    "jira": {"jira-setup", "jira-work", "jira-test"},
    "figma": {"figma-setup"},
    "ui": {"verify-ui", "frontend-ui-engineering", "browser-testing-with-devtools", "accessibility-engineering"},
}
MAPPER = Path(".agents/skills/codebase-map/scripts/map_workspace.py")

KNOWN_MODELS = {
    "agy": ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-2.5-pro"],
    "codex": ["gpt-5.6-terra", "gpt-6-luna", "gpt-5.6-luna"],
    "claude": ["sonnet", "opus", "haiku", "claude-3-7-sonnet", "claude-3-5-sonnet"],
}

DEFAULT_ROLE_MODELS = {
    "claude": {
        "pm": "sonnet",
        "tech-lead": "opus",
        "developer": "sonnet",
        "git-sync": "haiku",
        "reviewer": "opus",
        "qa": "sonnet",
        "ticket-analyst": "haiku",
        "interviewer": "haiku",
        "supervisor": "haiku",
        "ba": "sonnet",
        "architect": "opus",
    },
    "agy": {
        "pm": "gemini-4-hydrogen",
        "tech-lead": "gemini-4-hydrogen",
        "developer": "gemini-4-hydrogen",
        "git-sync": "gemini-4-hydrogen",
        "reviewer": "gemini-4-hydrogen",
        "qa": "gemini-4-hydrogen",
        "ticket-analyst": "gemini-4-hydrogen",
        "interviewer": "gemini-4-hydrogen",
        "supervisor": "gemini-4-hydrogen",
        "ba": "gemini-4-hydrogen",
        "architect": "gemini-4-hydrogen",
    },
    "codex": {
        "pm": "gpt-5.6-terra",
        "tech-lead": "gpt-5.6-terra",
        "developer": "gpt-5.6-terra",
        "git-sync": "gpt-6-luna",
        "reviewer": "gpt-5.6-terra",
        "qa": "gpt-5.6-terra",
        "ticket-analyst": "gpt-6-luna",
        "interviewer": "gpt-6-luna",
        "supervisor": "gpt-6-luna",
        "ba": "gpt-5.6-terra",
        "architect": "gpt-5.6-terra",
    },
}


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


def map_workspace(target: Path, pre_commit_checks: bool = False) -> dict:
    """Write docs/codebase-map.* and install the refresh hooks; returns the apps found."""
    cmd = [sys.executable, str(target / MAPPER), str(target), "--install-hooks"]
    if pre_commit_checks:
        cmd.append("--pre-commit-checks")
    out = subprocess.run(cmd, capture_output=True, text=True)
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
        flag = engine["effort_flag"]
        command.extend(shlex.split(flag.replace("{effort}", effort)) if "{effort}" in flag else [flag, effort])
    if engine.get("prompt_flag"):  # agy reads its prompt only via -i, not a bare argument
        command.append(engine["prompt_flag"])
    if engine.get("env"):  # e.g. deny rules that keep an auto-approving engine safe
        command = ["env", *(f"{k}={v}" for k, v in engine["env"].items()), *command]
    return shlex.join(command)


def resolve_roles_summary(roles: dict, installed: set[str]) -> list[str]:
    """Format human-readable role engine, model, and effort resolution lines with fallbacks."""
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
        fb_note = f" [fallback from {orig}]" if is_fb else ""

        fallbacks = [c for c in chain if c != choice]
        fb_str = " → ".join(f"{c.get('engine')} ({c.get('model')})" for c in fallbacks)
        fb_display = f" | fallback: {fb_str}" if fb_str else ""
        lines.append(f"{role:<15} → {engine_name} ({model_name} · effort: {effort}){fb_note}{fb_display}")
    return lines


def build_fallback_chain(role: str, engine_order: list[str], custom_models: dict[str, str] | None = None) -> list[dict]:
    """Build a complete chain for a role across given engines with appropriate models."""
    custom = custom_models or {}
    chain = []
    for eng in engine_order:
        model = custom.get(eng) or DEFAULT_ROLE_MODELS.get(eng, {}).get(role, "")
        chain.append({"engine": eng, "model": model})
    return chain


def apply_profile(roles: dict, profile_name: str) -> dict:
    """Apply a preset engine configuration across roles, ensuring complete fallback chains."""
    # opt_in engines have no default models: presets leave them out, you add them to a chain yourself
    engine_names = [n for n, c in roles.get("engines", {}).items() if not c.get("opt_in")] or ["claude", "agy", "codex"]
    profile = profile_name.lower().replace("_", "-")

    if profile in ("all-claude", "claude"):
        order = ["claude", "agy", "codex"]
        order = [e for e in order if e in engine_names] + [e for e in engine_names if e not in order]
        for role, cfg in roles.get("roles", {}).items():
            cfg["chain"] = build_fallback_chain(role, order)

    elif profile in ("all-agy", "agy", "gemini"):
        order = ["agy", "claude", "codex"]
        order = [e for e in order if e in engine_names] + [e for e in engine_names if e not in order]
        for role, cfg in roles.get("roles", {}).items():
            cfg["chain"] = build_fallback_chain(role, order)

    elif profile in ("all-codex", "codex", "openai"):
        order = ["codex", "claude", "agy"]
        order = [e for e in order if e in engine_names] + [e for e in engine_names if e not in order]
        for role, cfg in roles.get("roles", {}).items():
            cfg["chain"] = build_fallback_chain(role, order)

    elif profile in ("balanced", "balanced-mix", "mix", "3-way", "all"):
        mix_assignments = {
            "pm": ["claude", "agy", "codex"],
            "tech-lead": ["claude", "codex", "agy"],
            "developer": ["claude", "codex", "agy"],
            "git-sync": ["agy", "claude", "codex"],
            "reviewer": ["codex", "claude", "agy"],
            "qa": ["agy", "codex", "claude"],
            "ticket-analyst": ["claude", "agy", "codex"],
            "interviewer": ["claude", "agy", "codex"],
            "supervisor": ["claude", "agy", "codex"],
            "ba": ["claude", "agy", "codex"],
            "architect": ["claude", "codex", "agy"],
        }
        for role, cfg in roles.get("roles", {}).items():
            order = mix_assignments.get(role, ["claude", "agy", "codex"])
            order = [e for e in order if e in engine_names] + [e for e in engine_names if e not in order]
            cfg["chain"] = build_fallback_chain(role, order)

    elif profile in ("claude-agy", "agy-claude"):
        pair_assignments = {
            "pm": ["claude", "agy", "codex"],
            "tech-lead": ["claude", "agy", "codex"],
            "developer": ["claude", "agy", "codex"],
            "git-sync": ["agy", "claude", "codex"],
            "reviewer": ["agy", "claude", "codex"],
            "qa": ["agy", "claude", "codex"],
            "ticket-analyst": ["claude", "agy", "codex"],
            "interviewer": ["claude", "agy", "codex"],
            "supervisor": ["claude", "agy", "codex"],
            "ba": ["claude", "agy", "codex"],
            "architect": ["claude", "agy", "codex"],
        }
        for role, cfg in roles.get("roles", {}).items():
            order = pair_assignments.get(role, ["claude", "agy", "codex"])
            order = [e for e in order if e in engine_names] + [e for e in engine_names if e not in order]
            cfg["chain"] = build_fallback_chain(role, order)

    elif profile in ("agy-codex", "codex-agy"):
        pair_assignments = {
            "pm": ["codex", "agy", "claude"],
            "tech-lead": ["codex", "agy", "claude"],
            "developer": ["codex", "agy", "claude"],
            "git-sync": ["agy", "codex", "claude"],
            "reviewer": ["codex", "agy", "claude"],
            "qa": ["agy", "codex", "claude"],
            "ticket-analyst": ["agy", "codex", "claude"],
            "interviewer": ["agy", "codex", "claude"],
            "supervisor": ["agy", "codex", "claude"],
            "ba": ["agy", "codex", "claude"],
            "architect": ["codex", "agy", "claude"],
        }
        for role, cfg in roles.get("roles", {}).items():
            order = pair_assignments.get(role, ["codex", "agy", "claude"])
            order = [e for e in order if e in engine_names] + [e for e in engine_names if e not in order]
            cfg["chain"] = build_fallback_chain(role, order)

    elif profile in ("claude-codex", "codex-claude"):
        pair_assignments = {
            "pm": ["claude", "codex", "agy"],
            "tech-lead": ["claude", "codex", "agy"],
            "developer": ["claude", "codex", "agy"],
            "git-sync": ["codex", "claude", "agy"],
            "reviewer": ["codex", "claude", "agy"],
            "qa": ["claude", "codex", "agy"],
            "ticket-analyst": ["codex", "claude", "agy"],
            "interviewer": ["codex", "claude", "agy"],
            "supervisor": ["codex", "claude", "agy"],
            "ba": ["codex", "claude", "agy"],
            "architect": ["claude", "codex", "agy"],
        }
        for role, cfg in roles.get("roles", {}).items():
            order = pair_assignments.get(role, ["claude", "codex", "agy"])
            order = [e for e in order if e in engine_names] + [e for e in engine_names if e not in order]
            cfg["chain"] = build_fallback_chain(role, order)

    return roles


def configure_roles(roles: dict, input_fn=input, print_fn=print, preset: str | None = None) -> dict:
    """Interactively choose engine presets or fine-tune preferred engine, models, and fallback chains per role."""
    engines = roles.get("engines", {})
    if not engines:
        print_fn("      No engines are configured; keeping roles.json unchanged.")
        return roles

    engine_names = list(engines)

    if preset:
        roles = apply_profile(roles, preset)
        return roles

    print_fn("\nEngine & Model Configuration Profile:")
    print_fn("  1. All Claude         (Anthropic stack: opus/sonnet/haiku · AGY+Codex failovers)")
    print_fn("  2. All AGY            (Google stack: gemini-4-hydrogen · Claude+Codex failovers)")
    print_fn("  3. All Codex          (OpenAI stack: gpt-5.6-terra/gpt-6-luna · Claude+AGY failovers)")
    print_fn("  4. Balanced 3-Way Mix (Claude Lead/Dev, Codex Reviewer, AGY QA/Git-Sync)")
    print_fn("  5. Two-Engine Mix     (Claude+AGY, AGY+Codex, or Claude+Codex)")
    print_fn("  6. Custom             (Configure engine and model role-by-role)")

    try:
        raw_choice = input_fn("Select profile [4]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        raw_choice = "4"

    if raw_choice in ("1", "all-claude", "claude"):
        return apply_profile(roles, "all-claude")
    elif raw_choice in ("2", "all-agy", "agy"):
        return apply_profile(roles, "all-agy")
    elif raw_choice in ("3", "all-codex", "codex"):
        return apply_profile(roles, "all-codex")
    elif raw_choice in ("4", "balanced", "", "mix"):
        return apply_profile(roles, "balanced")
    elif raw_choice in ("5", "two", "pair", "two-engine"):
        print_fn("\nSelect 2-engine pair:")
        print_fn("  1. Claude + AGY    (Claude Lead/Dev · AGY QA/Sync/Review · Codex safety)")
        print_fn("  2. AGY + Codex     (Codex Lead/Dev/Review · AGY QA/Sync · Claude safety)")
        print_fn("  3. Claude + Codex  (Claude Lead/Dev/QA · Codex Review/Sync · AGY safety)")
        pair_choice = input_fn("Pair choice [1]: ").strip()
        if pair_choice in ("2", "agy-codex"):
            return apply_profile(roles, "agy-codex")
        elif pair_choice in ("3", "claude-codex"):
            return apply_profile(roles, "claude-codex")
        else:
            return apply_profile(roles, "claude-agy")

    # Custom role-by-role configuration
    for role, config in roles.get("roles", {}).items():
        chain = config.get("chain", [])
        current_engine = chain[0].get("engine") if chain else engine_names[0]
        default_engine = current_engine if current_engine in engines else engine_names[0]
        curr_model = chain[0].get("model", "-") if chain else "-"
        print_fn(f"\nConfigure {role} (current: {current_engine} / {curr_model})")
        for index, name in enumerate(engine_names, 1):
            print_fn(f"  {index}. {name} ({engines[name].get('bin', 'no CLI')})")
        try:
            raw_engine = input_fn(f"Engine [{engine_names.index(default_engine) + 1}]: ").strip()
        except (EOFError, KeyboardInterrupt):
            raw_engine = ""
        selected_engine = default_engine
        if raw_engine:
            try:
                selected_engine = engine_names[int(raw_engine) - 1]
            except (ValueError, IndexError):
                if raw_engine in engines:
                    selected_engine = raw_engine
                else:
                    print_fn(f"  Unknown engine; keeping {default_engine}.")

        # Model resolution with KNOWN_MODELS
        models = list(dict.fromkeys(
            KNOWN_MODELS.get(selected_engine, []) +
            [item.get("model") for role_config in roles.get("roles", {}).values()
             for item in role_config.get("chain", [])
             if item.get("engine") == selected_engine and item.get("model")]
        ))
        existing = next((item.get("model") for item in chain if item.get("engine") == selected_engine), None)
        default_model = existing or DEFAULT_ROLE_MODELS.get(selected_engine, {}).get(role) or (models[0] if models else "")
        if models:
            print_fn("  Models: " + ", ".join(f"{i}. {model}" for i, model in enumerate(models, 1)))
        prompt = f"Model [{default_model}]: " if default_model else "Model: "
        try:
            raw_model = input_fn(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            raw_model = ""
        selected_model = default_model
        if raw_model:
            try:
                selected_model = models[int(raw_model) - 1]
            except (ValueError, IndexError):
                selected_model = raw_model

        # Build fallback chain with remaining engines preserved
        fallback_engines = [e for e in engine_names if e != selected_engine]
        remaining = []
        for eng in fallback_engines:
            existing_fb = next((item for item in chain if item.get("engine") == eng), None)
            fb_model = existing_fb.get("model") if existing_fb else DEFAULT_ROLE_MODELS.get(eng, {}).get(role, "")
            remaining.append({"engine": eng, "model": fb_model})

        config["chain"] = [{"engine": selected_engine, "model": selected_model}, *remaining]
    return roles


def write_role_skills(target: Path, roles: dict, source: str) -> int:
    """Write docs/role-skills.md: per role, chain[0] engine/model and the kit skills its template names."""
    rows = []
    for role, cfg in (roles.get("roles") or {}).items():
        tpl = CORE_TEMPLATES / f"{role}.md"
        if not tpl.is_file():
            continue
        first = (cfg.get("chain") or [{}])[0]
        names = {n for n in re.findall(r"`([a-z0-9-]+)`", tpl.read_text()) if (CORE_SKILLS / n / "SKILL.md").is_file()}
        skills = ", ".join(f"`{n}`" for n in sorted(names))
        rows.append(f"| {role} | {first.get('engine') or '-'} | {first.get('model') or '-'} | {skills} |")
    doc = target / "docs" / "role-skills.md"
    doc.parent.mkdir(exist_ok=True)
    doc.write_text(
        f"<!-- Generated by agentkit (scripts/bootstrap.py) from core/templates and {source}. "
        "Do not edit: rerun `agentkit --update`. -->\n# Role skills\n\n"
        "Which kit skills each role's Herdr template names, and the engine/model it prefers "
        "(first entry of its roles.json chain).\n\n| Role | Engine | Model | Skills |\n|---|---|---|---|\n"
        + "\n".join(rows) + "\n")
    return len(rows)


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


def install_agy_hooks(hooks_file: Path, source: Path, hook_script: Path) -> None:
    """Write AGY hooks.json (or update an existing one), pointing every herdr_hook.py
    command at the absolute script path so it resolves from any cwd or nested repo."""
    try:
        data = json.loads((hooks_file if hooks_file.exists() else source).read_text())
    except (OSError, ValueError):
        return  # unreadable project-owned file: leave it alone
    cmd = f"python3 {shlex.quote(str(hook_script.resolve()))}"

    def walk(node):
        if isinstance(node, dict):
            if "herdr_hook.py" in str(node.get("command", "")):
                node["command"] = cmd
            if "matcher" in node and ("run_command" in node["matcher"]):
                node["matcher"] = "run_command|invoke_subagent"
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    hooks_file.write_text(json.dumps(data, indent=2) + "\n")


def ensure_gitignore_entries(target: Path, entries: list[str]) -> None:
    """Ensure essential patterns (.worktrees/, docs/task-plans/) are in target's .gitignore."""
    gi = target / ".gitignore"
    if not gi.exists():
        return
    try:
        content = gi.read_text()
        missing = [e for e in entries if e not in content]
        if missing:
            with gi.open("a") as f:
                if not content.endswith("\n"):
                    f.write("\n")
                f.write("\n# Agent workspace worktrees & task plans\n")
                for e in missing:
                    f.write(f"{e}\n")
    except OSError:
        pass


def update_governance_rules(target: Path) -> None:
    """Ensure existing project AGENTS.md and GEMINI.md have the latest Section 3 rules
    (task-scoped naming, worktree isolation, top-level dispatch) without overwriting project facts."""
    agents_file = target / "AGENTS.md"
    if agents_file.exists():
        try:
            content = agents_file.read_text()
            if "Task-scoped terminal naming" not in content and "## 3. Multi-agent work (Herdr)" in content:
                # Replace Section 3 block with updated block
                updated_sec3 = (
                    "## 3. Multi-agent work (Herdr)\n\n"
                    "When `hc` is on `PATH`, follow the `herdr-protocol` skill. The rules that never bend:\n\n"
                    "> **Mandatory top-level dispatch gate (PM session never executes):** When `/multi-agent-feature-development`, `/pm`, or `/jira-work` is invoked in an interactive session, that session acts strictly as **PM**. It is FORBIDDEN from performing codebase exploration, writing task plans (`01-understanding.md`, `03-implementation-plan.md`), or modifying code. Its mandatory first action is to spawn the AI Agent Supervisor via `agentkit supervise <task> --lead lead-<alias> --pm $HC_TERMINAL_ID --brief \"...\"` (it spawns and supervises `lead-<alias>`; the PM never runs a blocking watch).\n"
                    "> **Task-scoped terminal naming & zero cross-task interference:** Name every worker `<role>-<task>[-<ticket>]` (e.g. `lead-<task>`, `dev-<task>-T01`, `rev-<task>-T01`, `qa-<task>-T01`, `interview-<task>`) with `--label task=<task>`. Sessions and agents are STRICTLY FORBIDDEN from reading, sending input to, modifying, or killing terminals belonging to another task.\n"
                    "> **Working Tree Isolation (`.worktrees/`):** When concurrent tasks run, provision an isolated Git Worktree (`git worktree add .worktrees/<task> -b feature/<task> origin/<base>`) and set `--cwd <repo>/.worktrees/<task>` for all task workers so parallel sessions never collide on branch checkouts or uncommitted files. Clean up via `git worktree remove .worktrees/<task>` upon merge.\n"
                    "> **Targeted Staging (Never blanket `git add .`):** Never run blanket `git add .`, `git add -A`, or `git commit -a`. Only stage the specific files within the ticket's scope (`git add <file1> <file2>`).\n"
                    "> **Never spawn in-process subagents** (Claude `Task`/`Agent`, AGY `invoke_subagent`, Codex background tasks). Every worker is a Herdr terminal: `hc run --bg --name <name> <role> \"<brief>\"`. In-process subagents are invisible in the Herdr GUI/mobile and break engine failover.\n"
                    "> **Herdr sandbox bypass**: `hc` requires host Unix socket access (`/run/user/...`, `~/.local/state/herdr-core`). Commands calling `hc` must be executed with sandbox bypass (`BypassSandbox: true`).\n"
                    "> **Active supervision is mandatory (Never blind `hc wait`):** After dispatching a worker, never run a silent blocking `hc wait <name>`. Always supervise actively with `agentkit watch <name>` (or stream `hc read --lines 25 <name>`). Relay milestone progress to the user, detect prompts/quotas immediately, and intervene if blocked.\n"
                    "> **Strict role separation (No direct implementation by Lead):** When acting as Tech Lead or orchestrator, you are **STRICTLY FORBIDDEN** from editing, creating, or refactoring codebase files yourself. You must NEVER perform silent role substitution. Every implementation ticket MUST be dispatched to a Herdr worker terminal (`hc run --bg --name dev-<task>-Txx --label task=<task> --label role=developer developer \"...\"`). Direct code editing by the Lead is an immediate protocol violation.\n"
                    "> **No silent role substitution:** If `hc` dispatch fails (e.g. sandbox permissions, socket error, daemon offline), never silently take over the worker's role or run their tasks yourself. If Herdr daemon is stopped (`server stopped`), never assume the user wants you to bypass Herdr. STOP IMMEDIATELY, notify the user that Herdr is offline, and instruct them to run `herdr` or `hc server start`. Only proceed with single-agent execution if the user explicitly orders it.\n"
                )
                pattern = re.compile(r"## 3\. Multi-agent work \(Herdr\)\n\n.*?(?=\n## 4\. The disk is the memory|\Z)", re.DOTALL)
                new_content = pattern.sub(updated_sec3, content)
                if new_content != content:
                    agents_file.write_text(new_content)
                    print("      AGENTS.md: updated Section 3 multi-agent rules")
        except OSError:
            pass

    gemini_file = target / "GEMINI.md"
    if gemini_file.exists():
        try:
            content = gemini_file.read_text()
            if "Top-level dispatch mandate & task-scoped naming" not in content and "## Antigravity (AGY) notes" in content:
                updated_notes = (
                    "## Antigravity (AGY) notes\n\n"
                    "- **Top-level dispatch mandate & task-scoped naming:** When `/multi-agent-feature-development`, `/pm`, or `/jira-work` is invoked in an interactive session, that session acts strictly as **PM**. You are FORBIDDEN from performing codebase exploration, writing `01-understanding.md` / `03-implementation-plan.md`, or modifying code. Your mandatory first action is to spawn the AI Agent Supervisor via `agentkit supervise <task> --lead lead-<alias> --pm $HC_TERMINAL_ID --brief \"...\"` (it spawns and supervises `lead-<alias>`; the PM never runs a blocking watch).\n"
                    "- **Absolute ban on Lead direct implementation:** When acting as Coordinator, Tech Lead, or running any multi-agent workflow (`multi-agent-feature-development`, `jira-work`), you are **STRICTLY FORBIDDEN** from editing, creating, or deleting codebase files directly. You are the Lead, NOT the developer. Every ticket MUST be dispatched to a Herdr worker terminal with task-scoped naming (`hc run --bg --name dev-<task>-Txx --label task=<task> --label role=developer developer \"...\"`, `rev-<task>-Txx` for reviewers, `qa-<task>-Txx` for QA). Direct code editing by the Lead is an immediate protocol violation. Zero cross-task interference: never touch terminals belonging to other tasks.\n"
                )
                pattern = re.compile(r"## Antigravity \(AGY\) notes\n\n- \*\*Top-level dispatch.*?(?=- \*\*Never call `invoke_subagent`|\Z)", re.DOTALL)
                new_content = pattern.sub(updated_notes, content)
                if new_content == content and "## Antigravity (AGY) notes" in content:
                    pattern_alt = re.compile(r"## Antigravity \(AGY\) notes\n\n", re.DOTALL)
                    new_content = pattern_alt.sub(updated_notes, content)
                if new_content != content:
                    gemini_file.write_text(new_content)
                    print("      GEMINI.md: updated Antigravity notes")
        except OSError:
            pass
def install_codex_hooks(hooks_file: Path, source: Path, hook_script: Path) -> None:
    """Install/update the Codex hook while preserving unrelated project hooks."""
    try:
        data = json.loads((hooks_file if hooks_file.exists() else source).read_text())
    except (OSError, ValueError):
        return

    command = f"python3 {shlex.quote(str(hook_script.resolve()))}"
    events = data.setdefault("hooks", {})
    pre_tool = events.setdefault("PreToolUse", [])
    for entry in pre_tool:
        if isinstance(entry, dict):
            entry["hooks"] = [
                hook for hook in entry.get("hooks", [])
                if not (isinstance(hook, dict) and "herdr_hook.py" in str(hook.get("command", "")))
            ]
    pre_tool[:] = [entry for entry in pre_tool
                   if not (isinstance(entry, dict) and "hooks" in entry and not entry["hooks"])]
    pre_tool.append({
        "matcher": "^Bash$",
        "hooks": [{"type": "command", "command": command, "timeout": 10}],
    })
    hooks_file.parent.mkdir(parents=True, exist_ok=True)
    hooks_file.write_text(json.dumps(data, indent=2) + "\n")


def configure_claude_permissions(claude_dir: Path) -> None:
    """Ensure Claude Code auto-allows Herdr CLI commands without permission prompts
    and enforces deny/ask gates via permissions and PreToolUse hook."""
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

    deny = set(perms.get("deny", []))
    deny.update(["Bash(hc wait*)", "Task(*)", "Agent(*)"])
    perms["deny"] = sorted(deny)

    ask = set(perms.get("ask", []))
    ask.update(["Bash(git push*)", "Bash(gh pr create*)", "Bash(gh pr merge*)"])
    perms["ask"] = sorted(ask)

    hooks = data.setdefault("hooks", {})
    pre_tool = hooks.setdefault("PreToolUse", [])
    hook_cmd = 'python3 "$CLAUDE_PROJECT_DIR"/.agents/scripts/herdr_hook.py'
    # Drop every herdr_hook entry (relative/absolute/old matcher) so reruns leave exactly one.
    for entry in pre_tool:
        if isinstance(entry, dict):
            entry["hooks"] = [h for h in entry.get("hooks", []) if not (isinstance(h, dict) and "herdr_hook.py" in str(h.get("command", "")))]
    pre_tool[:] = [e for e in pre_tool if not (isinstance(e, dict) and "hooks" in e and not e["hooks"])]
    pre_tool.append({
        "matcher": "Bash|Agent|Task",
        "hooks": [{"type": "command", "command": hook_cmd, "timeout": 10}],
    })

    settings_file.write_text(json.dumps(data, indent=2) + "\n")


def merge_builtin_roles(roles_path: Path) -> list[str] | None:
    """Append built-in roles/engines the project's roles.json lacks. Never alters existing keys.
    Returns the added names (empty = nothing to do), or None if the file is unreadable (left untouched)."""
    try:
        mine = json.loads(roles_path.read_text())
        builtin = json.loads((CORE_CONFIG / "roles.json").read_text())
        if not isinstance(mine, dict) or not all(isinstance(mine.setdefault(k, {}), dict) for k in ("roles", "engines")):
            raise ValueError("unexpected shape")
    except (OSError, ValueError) as e:
        print(f"      WARNING: .agents/roles.json left untouched, cannot merge built-in roles: {e}")
        return None
    added = [f"{k[:-1]}:{n}" if k == "engines" else n for k in ("roles", "engines") for n in builtin.get(k, {}) if n not in mine[k]]
    for k in ("roles", "engines"):
        for n, v in builtin.get(k, {}).items():
            mine[k].setdefault(n, v)
    if added:
        roles_path.write_text(json.dumps(mine, indent=2) + "\n")
    return added


def bootstrap(target: Path, update: bool, skip: set[str], configure: bool = False, preset: str | None = None, pre_commit_checks: bool = False) -> None:
    if not target.is_dir():
        sys.exit(f"Error: target directory '{target}' does not exist.")
    print(f"\nagent-workspace-kit → {target}{'  (update)' if update else ''}\n")

    stack = detect_stack(target)
    print("[1/7] Stack")
    for key in ("languages", "frameworks", "databases", "testing"):
        print(f"      {key:<11}: {', '.join(stack[key]) or '-'}")
    print(f"      {'monorepo':<11}: {'yes' if stack['monorepo'] else 'no'} · package manager: {stack['package_manager'] or '-'}")

    roles_path = target / ".agents" / "roles.json"
    merge_note = None
    if update and roles_path.exists() and (added := merge_builtin_roles(roles_path)) is not None:
        merge_note = f"roles.json: added {', '.join(added)}" if added else "roles.json: up to date"
    roles_source = ".agents/roles.json" if roles_path.exists() else "core/config/roles.json"
    bad_shape = False
    skip_note = "; --configure/--preset skipped, fix the file first" if configure or preset else ""
    try:
        template_roles = json.loads(roles_path.read_text()) if roles_path.exists() else json.loads((CORE_CONFIG / "roles.json").read_text())
        if not isinstance(template_roles, dict) or not all(isinstance(template_roles.get(k, {}), dict) for k in ("roles", "engines")):
            print(f"      WARNING: .agents/roles.json left untouched: unexpected shape (expected objects for roles and engines){skip_note}")
            template_roles, bad_shape = {}, True
    except (OSError, ValueError) as e:
        template_roles = {}
        if roles_path.exists():
            print(f"      WARNING: .agents/roles.json left untouched: invalid JSON ({e}){skip_note}")
            bad_shape = True
    if not configure and not preset and sys.stdin.isatty() and not update and not roles_path.exists():
        try:
            ans = input("Configure preferred CLI engines & models per role? [y/N]: ").strip().lower()
            if ans in ("y", "yes"):
                configure = True
        except (EOFError, KeyboardInterrupt):
            pass

    if (configure or preset) and not bad_shape:
        template_roles = configure_roles(template_roles, preset=preset)
        roles_path.parent.mkdir(parents=True, exist_ok=True)
        roles_path.write_text(json.dumps(template_roles, indent=2) + "\n")
        roles_source = ".agents/roles.json (configured)"
    installed = available_engines(template_roles)
    count = install_templates(update or configure or bool(preset), template_roles)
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
    apps = map_workspace(target, pre_commit_checks=pre_commit_checks)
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
            removed = False
            for parent in (agents_skills, claude_skills):
                old_dir = parent / old
                if old_dir.is_dir() and not old_dir.is_symlink():
                    shutil.rmtree(old_dir)
                    removed = True
                elif old_dir.is_file() or old_dir.is_symlink():
                    old_dir.unlink()
                    removed = True
            if removed:
                print(f"      retired: removed '{old}' (now part of '{new}')")

    if CORE_REFERENCES.is_dir():
        agents_refs = target / ".agents" / "references"
        claude_refs = target / ".claude" / "references"
        agents_refs.mkdir(parents=True, exist_ok=True)
        claude_refs.mkdir(parents=True, exist_ok=True)
        install_tree(CORE_REFERENCES, agents_refs, update)
        install_tree(CORE_REFERENCES, claude_refs, update)

    roles = target / ".agents" / "roles.json"
    state = (merge_note or "kept (project-owned)") if roles.exists() else "created"
    if state == "created":
        shutil.copy2(CORE_CONFIG / "roles.json", roles)

    hooks_file = target / ".agents" / "hooks.json"
    hook_scripts_dir = target / ".agents" / "scripts"
    hook_scripts_dir.mkdir(parents=True, exist_ok=True)
    hook_script = hook_scripts_dir / "herdr_hook.py"
    shutil.copy2(CORE_CONFIG / "herdr_hook.py", hook_script)
    hook_script.chmod(0o755)
    hook_state = "kept (project-owned)" if hooks_file.exists() else "created"
    install_agy_hooks(hooks_file, CORE_CONFIG / "hooks.json", hook_script)

    codex_hooks_file = target / ".codex" / "hooks.json"
    codex_hook_state = "kept (project-owned)" if codex_hooks_file.exists() else "created"
    install_codex_hooks(codex_hooks_file, CORE_CONFIG / "codex_hooks.json", hook_script)

    print(f"[5/7] Failover matrix: .agents/roles.json {state} · AGY hooks: {hook_state} · Codex hooks: {codex_hook_state}")

    ensure_gitignore_entries(target, [".worktrees/", "docs/task-plans/"])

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

    if update:
        update_governance_rules(target)

    if pre_commit_checks:
        map_workspace(target, pre_commit_checks=True)

    inventory = target / "docs" / "SKILL_INVENTORY.md"
    inventory.parent.mkdir(exist_ok=True)
    if inventory.exists():
        print("[7/7] docs/SKILL_INVENTORY.md: kept (compare with the kit copy after --update)")
    else:
        shutil.copy2(CORE_CONFIG / "SKILL_INVENTORY.md", inventory)
        print("[7/7] docs/SKILL_INVENTORY.md: created")
    n = write_role_skills(target, template_roles, roles_source)
    print(f"[7/7] docs/role-skills.md: generated ({n} roles, from {roles_source})")

    print("\nNext: fill in the `_fill in_` Project facts in AGENTS.md (or run the agent-architect skill),")
    print("then start with:")
    print('  Terminal   :  hc run --name pm pm "<task>"')
    print('  Agent chat :  /pm "<task>"\n')


def cmd_supervise(argv: list[str]) -> int:
    """`agentkit supervise`: spawn the AI Agent Supervisor terminal (sup-<alias>, role supervisor), and the Lead if --brief."""
    from datetime import datetime
    from rotate_worker import read_terminal, resume_brief
    ap = argparse.ArgumentParser(prog="agentkit supervise", description="Spawn the AI Agent Supervisor for one task's Tech Lead.")
    ap.add_argument("task")
    ap.add_argument("--lead", required=True, help="Lead terminal name (e.g. lead-<alias>)")
    ap.add_argument("--pm", required=True, help="terminal that receives NEEDS_USER lines")
    ap.add_argument("--brief", default=None, help="Lead brief; without it the Lead is not spawned here: if it is not live, the supervisor cold-resumes it")
    ap.add_argument("--target", default=".", help="repo root (default: current)")
    ap.add_argument("--dry-run", action="store_true", help="print the planned hc run commands, spawn nothing")
    a = ap.parse_args(argv)
    target = Path(a.target).resolve()
    sup_name = "sup-" + a.lead.removeprefix("lead-")
    labels = ["--cwd", str(target), "--label", f"task={a.task}"]
    if a.dry_run:
        print(f'[dry-run] would run: hc run --bg --name {sup_name} --parent "$HC_TERMINAL_ID" {" ".join(labels)} --label role=supervisor supervisor <brief>')
        if a.brief:
            print(f"[dry-run] would run: hc run --bg --name {a.lead} --parent <sup address> {' '.join(labels)} --label role=tech-lead tech-lead <brief>")
        return 0
    info = read_terminal(sup_name)
    if info is not None and info.get("state") == "live":
        print(f"Error: terminal '{sup_name}' is already live.", file=sys.stderr)
        return 1
    sup_brief = (
        f"You are the AI Supervisor for task {a.task} ({sup_name}). Your Tech Lead is {a.lead}. Your PM is {a.pm}. Target repo: {target}. "
        f"Follow core/skills/ai-agent-supervisor/SKILL.md: actively supervise {a.lead}, route event messages "
        f"(forward NEEDS_USER: to PM {a.pm}; on USER_STEERING: run agentkit persist-steering {a.task} --text ... --from {a.pm}, then relay it to {a.lead}), "
        "run agentkit check-quality before approving ROTATE:, and execute intelligent rotation when safe. "
        f"When PROGRESS.md says Status: COMPLETE and {a.lead} is idle: hc send {a.pm} \"COMPLETE: {a.task}\", log it, exit. "
        "HARD-HALT: <reason> (failed rotation/failover/restart or corrupt plan): send it to the PM, log it, never retry, keep running. "
    )
    if not a.brief:  # with --brief the Lead is spawned right after this terminal; a cold-resume clause would race that spawn
        sup_brief += (
            f" On start, if {a.lead} is not live, spawn it with hc run --bg --name {a.lead} --parent <your address> --cwd {target} --label task={a.task} --label role=tech-lead tech-lead "
            f"\"{resume_brief(a.task, sup_name)}\" and log RESTART {a.lead}."
        )
    parent = os.environ.get("HC_TERMINAL_ID")

    def spawn(name: str, role: str, brief: str, parent_id: str | None) -> int:
        cmd = ["hc", "run", "--bg", "--name", name, *(["--parent", parent_id] if parent_id else []), *labels,
               "--label", f"role={role}", role, brief]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        except OSError as e:
            print(f"Error: failed to execute hc: {e}", file=sys.stderr)
            return 127
        if res.returncode != 0:
            print(f"Error: could not spawn {name}: {res.stderr.strip()}", file=sys.stderr)
        return res.returncode

    log = target / "docs" / "task-plans" / a.task / "supervisor.log"

    def write_log(kind: str, text: str) -> None:
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a") as f:
                f.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {kind} {text}\n")
        except OSError as e:
            print(f"supervisor.log unwritable ({e})", file=sys.stderr)

    if (rc := spawn(sup_name, "supervisor", sup_brief, parent)) != 0:
        return rc
    write_log("SPAWNED", sup_name)
    if a.brief:
        lead_info = read_terminal(a.lead)
        if lead_info is not None and lead_info.get("state") == "live":
            write_log("ATTACHED", a.lead)
        else:
            sup_info = read_terminal(sup_name) or {}
            if (rc := spawn(a.lead, "tech-lead", a.brief, sup_info.get("address") or sup_name)) != 0:
                write_log("FAILED", a.lead)
                return rc
            write_log("SPAWNED", a.lead)
    print(f"Spawned AI Supervisor {sup_name} (role: supervisor) for task {a.task}")
    return 0


def run_doctor():
    """Environment health check inspecting Herdr, audio, agent CLIs, and templates."""
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║             Agent Workspace Kit — Environment Doctor               ║")
    print("╚════════════════════════════════════════════════════════════════════╝\n")

    # 1. Herdr CLI & Daemon
    hc_path = shutil.which("hc")
    if hc_path:
        daemon_ok = False
        try:
            out = subprocess.check_output(["hc", "server", "status"], stderr=subprocess.DEVNULL, text=True)
            if "running" in out.lower():
                daemon_ok = True
        except Exception:
            pass
        status = "Ready (daemon running)" if daemon_ok else "CLI installed (server stopped; start via `herdr`)"
        print(f" ✔ Herdr Core (hc) ................... {status}")
    else:
        print(" ❌ Herdr Core (hc) ................... Missing (install from https://herdr.dev)")

    # 2. Audio Capture (arecord)
    arecord_path = shutil.which("arecord")
    if arecord_path:
        print(f" ✔ Audio Capture (arecord) .......... Ready ({arecord_path})")
    else:
        print(" ⚠️  Audio Capture (arecord) .......... Missing (install: sudo apt-get install alsa-utils)")

    # 3. Desktop Notifications (notify-send)
    notify_path = shutil.which("notify-send")
    if notify_path:
        print(f" ✔ Desktop Alerts (notify-send) ..... Ready ({notify_path})")
    else:
        print(" ℹ️  Desktop Alerts (notify-send) ..... Not installed (optional: sudo apt-get install libnotify-bin)")

    # 4. Coding Agent CLIs
    print(" 📋 Coding Agent CLIs:")
    for cli_name in ["agy", "claude", "codex"]:
        cli_path = shutil.which(cli_name)
        if cli_path:
            ver = ""
            try:
                out = subprocess.check_output([cli_name, "--version"], stderr=subprocess.DEVNULL, text=True).strip()
                ver = out.splitlines()[0] if out else ""
            except Exception:
                pass
            print(f"     • {cli_name.ljust(10)} ................... Ready {f'({ver})' if ver else ''}")
        else:
            print(f"     • {cli_name.ljust(10)} ................... Not in PATH")

    # 5. Herdr Role Templates
    templates_dir = Path.home() / ".config" / "herdr-core" / "templates"
    if templates_dir.exists() and any(templates_dir.iterdir()):
        count = len(list(templates_dir.glob("*.md")))
        print(f" ✔ Herdr Role Templates ............ Ready ({count} templates in {templates_dir})")
    else:
        print(f" ⚠️  Herdr Role Templates ............ None in {templates_dir} (run `./install.sh` or `agentkit` to install)")

    # 6. Rotation & Multi-Agent Tooling
    rotate_path = KIT_ROOT / "scripts" / "rotate_worker.py"
    if rotate_path.exists() and os.access(rotate_path, os.X_OK):
        print(f" ✔ Rotation Tooling (rotate) ........ Ready ({rotate_path.name})")
    else:
        print(" ⚠️  Rotation Tooling (rotate) ........ Missing or not executable")

    # 7. API Keys
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        masked = gemini_key[:4] + "..." + gemini_key[-4:] if len(gemini_key) > 8 else "***"
        print(f" ✔ GEMINI_API_KEY .................. Configured ({masked})")
    else:
        print(" ℹ️  GEMINI_API_KEY .................. Not set (optional: enables Gemini 2.5 single-pass audio STT)")

    print("\nDoctor check complete.")


if __name__ == "__main__":
    raw_args = sys.argv[1:]
    # Handle subcommands: 'agentkit doctor', 'agentkit configure [target]', 'agentkit update [target]', 'agentkit failover <worker>'
    if raw_args and raw_args[0] == "doctor":
        run_doctor()
        sys.exit(0)
    if raw_args and raw_args[0] == "failover":
        failover_script = KIT_ROOT / "scripts" / "failover.py"
        res = subprocess.run([sys.executable, str(failover_script), *raw_args[1:]])
        sys.exit(res.returncode)
    if raw_args and raw_args[0] == "rotate":
        rotate_script = KIT_ROOT / "scripts" / "rotate_worker.py"
        res = subprocess.run([sys.executable, str(rotate_script), *raw_args[1:]])
        sys.exit(res.returncode)
    if raw_args and raw_args[0] == "watch":
        watch_script = KIT_ROOT / "scripts" / "watch_worker.py"
        res = subprocess.run([sys.executable, str(watch_script), *raw_args[1:]])
        sys.exit(res.returncode)
    if raw_args and raw_args[0] == "supervise":
        sys.exit(cmd_supervise(raw_args[1:]))
    if raw_args and raw_args[0] == "check-quality":
        check_quality_script = KIT_ROOT / "scripts" / "check_quality.py"
        res = subprocess.run([sys.executable, str(check_quality_script), *raw_args[1:]])
        sys.exit(res.returncode)
    if raw_args and raw_args[0] == "persist-steering":
        persist_steering_script = KIT_ROOT / "scripts" / "persist_steering.py"
        res = subprocess.run([sys.executable, str(persist_steering_script), *raw_args[1:]])
        sys.exit(res.returncode)
    if raw_args and raw_args[0] == "sidecars":
        sidecars_script = KIT_ROOT / "scripts" / "teardown_sidecars.py"
        res = subprocess.run([sys.executable, str(sidecars_script), *raw_args[1:]])
        sys.exit(res.returncode)
    if raw_args and raw_args[0] in ("voice", "voice-prompt"):
        voice_script = KIT_ROOT / "scripts" / "voice_prompt.py"
        subprocess.run([sys.executable, str(voice_script), *raw_args[1:]])
        sys.exit(0)

    # Normalize positional subcommands like 'configure' or 'update'
    if raw_args and raw_args[0] == "configure":
        raw_args = ["--configure", *raw_args[1:]]
    elif raw_args and raw_args[0] == "update":
        raw_args = ["--update", *raw_args[1:]]

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("target", nargs="?", default=".", help="project or workspace folder (default: current)")
    parser.add_argument("--update", action="store_true", help="refresh kit skills and Herdr templates in place")
    parser.add_argument("--configure", action="store_true", help="interactively choose preferred engine and model for each role")
    parser.add_argument("--preset", default=None, choices=["all-claude", "all-agy", "all-codex", "balanced", "claude-agy", "agy-codex", "claude-codex"], help="preset engine profile")
    parser.add_argument("--install-pre-commit-checks", "--pre-commit-checks", dest="pre_commit_checks", action="store_true", help="install git pre-commit hook that runs Check commands from AGENTS.md")
    parser.add_argument("--skip", default="", help="comma list of optional groups: " + ",".join(SKIP_GROUPS))
    args = parser.parse_args(raw_args)

    # If target is mistakenly set to 'configure' or 'update'
    target_str = args.target
    is_conf = args.configure
    is_upd = args.update
    if target_str == "configure":
        target_str = "."
        is_conf = True
    elif target_str == "update":
        target_str = "."
        is_upd = True

    skip = {g for g in args.skip.split(",") if g}
    if skip - SKIP_GROUPS.keys():
        parser.error(f"unknown --skip group(s): {', '.join(sorted(skip - SKIP_GROUPS.keys()))}")
    bootstrap(Path(target_str).resolve(), is_upd, skip, is_conf, args.preset, pre_commit_checks=args.pre_commit_checks)
