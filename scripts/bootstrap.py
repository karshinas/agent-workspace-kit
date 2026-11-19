#!/usr/bin/env python3
"""
agent-workspace-kit · Project Bootstrapper
Scans any target project, configures the 4-tier skill ecosystem,
registers Herdr agent templates, and creates tailored instructions.
"""

import os
import sys
import shutil
import json
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
CORE_SKILLS = KIT_ROOT / "core" / "skills"
CORE_TEMPLATES = KIT_ROOT / "core" / "templates"
CORE_CONFIG = KIT_ROOT / "core" / "config"
HERDR_TEMPLATES_DIR = Path.home() / ".config" / "herdr-core" / "templates"

def detect_stack(target_path: Path):
    stack = {
        "languages": [],
        "frameworks": [],
        "databases": [],
        "testing": [],
        "monorepo": False
    }
    
    # Check package.json
    pkg_json = target_path / "package.json"
    if pkg_json.exists():
        stack["languages"].append("typescript/javascript")
        try:
            with open(pkg_json) as f:
                data = json.load(f)
                deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                if "next" in deps: stack["frameworks"].append("nextjs")
                if "react" in deps: stack["frameworks"].append("react")
                if "fastify" in deps: stack["frameworks"].append("fastify")
                if "express" in deps: stack["frameworks"].append("express")
                if "@nestjs/core" in deps: stack["frameworks"].append("nestjs")
                if "drizzle-orm" in deps: stack["databases"].append("drizzle")
                if "prisma" in deps or "@prisma/client" in deps: stack["databases"].append("prisma")
                if "playwright" in deps or "@playwright/test" in deps: stack["testing"].append("playwright")
                if "vitest" in deps: stack["testing"].append("vitest")
                if "jest" in deps: stack["testing"].append("jest")
                if "pnpm-workspace.yaml" in [p.name for p in target_path.iterdir()]:
                    stack["monorepo"] = True
        except Exception:
            pass

    # Check Python
    if (target_path / "pyproject.toml").exists() or (target_path / "requirements.txt").exists():
        stack["languages"].append("python")
        
    # Check Go / Rust
    if (target_path / "go.mod").exists(): stack["languages"].append("go")
    if (target_path / "Cargo.toml").exists(): stack["languages"].append("rust")
    
    return stack

def install_herdr_templates():
    HERDR_TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    count = 0
    for t in CORE_TEMPLATES.glob("*.md"):
        dest = HERDR_TEMPLATES_DIR / t.name
        if not dest.exists():
            shutil.copy2(t, dest)
            count += 1
    return count

def bootstrap(target_dir: str):
    target = Path(target_dir).resolve()
    if not target.exists():
        print(f"Error: Target directory '{target}' does not exist.")
        sys.exit(1)

    print(f"\n========================================================")
    print(f"  agent-workspace-kit · Bootstrapping Project")
    print(f"  Target: {target}")
    print(f"========================================================\n")

    # 1. Detect Stack
    stack = detect_stack(target)
    print(f"[1/5] Detected Stack:")
    print(f"      Languages : {', '.join(stack['languages']) or 'Generic'}")
    print(f"      Frameworks: {', '.join(stack['frameworks']) or 'None detected'}")
    print(f"      Databases : {', '.join(stack['databases']) or 'None detected'}")
    print(f"      Testing   : {', '.join(stack['testing']) or 'None detected'}")
    print(f"      Monorepo  : {'Yes' if stack['monorepo'] else 'No'}")

    # 2. Register Global Herdr Templates
    new_templates = install_herdr_templates()
    print(f"\n[2/5] Registered {new_templates} new Herdr templates in ~/.config/herdr-core/templates/")

    # 3. Create Project .agents and .claude directories
    agents_skills = target / ".agents" / "skills"
    claude_skills = target / ".claude" / "skills"
    docs_dir = target / "docs"

    agents_skills.mkdir(parents=True, exist_ok=True)
    claude_skills.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    # 4. Copy Core Skills
    copied_skills = 0
    for s in CORE_SKILLS.iterdir():
        if s.is_dir():
            dest_agents = agents_skills / s.name
            dest_claude = claude_skills / s.name
            if not dest_agents.exists():
                shutil.copytree(s, dest_agents)
            if not dest_claude.exists():
                shutil.copytree(s, dest_claude)
            copied_skills += 1

    print(f"[3/5] Installed {copied_skills} core skills into .agents/skills/ & .claude/skills/")

    # 5. Install Roles Failover Matrix
    roles_file = target / ".agents" / "roles.json"
    if not roles_file.exists():
        shutil.copy2(CORE_CONFIG / "roles.json", roles_file)
        print(f"[4/5] Installed 3-engine failover matrix: .agents/roles.json")

    # 6. Install Governance Instructions
    for fname, tname in [
        ("AGENTS.md", "AGENTS.md.template"),
        ("CLAUDE.md", "CLAUDE.md.template"),
        ("GEMINI.md", "GEMINI.md.template"),
    ]:
        dest = target / fname
        if not dest.exists():
            shutil.copy2(CORE_CONFIG / tname, dest)
            print(f"      Created {fname}")

    # 7. Install Skill Inventory
    dest_inv = docs_dir / "SKILL_INVENTORY.md"
    if not dest_inv.exists():
        shutil.copy2(CORE_CONFIG / "SKILL_INVENTORY.md", dest_inv)
        shutil.copy2(CORE_CONFIG / "SKILL_INVENTORY.md", target / ".agents" / "SKILL_INVENTORY.md")
        print(f"[5/5] Created docs/SKILL_INVENTORY.md")

    print(f"\n========================================================")
    print(f"  Project Successfully Initialized with agent-workspace-kit!")
    print(f"  - Trigger PM via:      hc run --name pm pm \"<task>\"")
    print(f"  - In Claude Code run:  /pm \"<task>\"")
    print(f"  - In Antigravity run:  /pm \"<task>\"")
    print(f"========================================================\n")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 bootstrap.py <path-to-project>")
        sys.exit(1)
    bootstrap(sys.argv[1])
