#!/usr/bin/env python3
"""Linter for skill references and restated-block decoupling.

Enforces:
1. No retired or duplicate skills exist in core/skills/.
2. Marker blocks for shared formats live only in their designated owners.
3. Role templates developer/reviewer/qa have a '## Output format' heading, and no
   core/templates/*.md references a retired skill in backticks.
4. Every skill frontmatter has valid YAML name, a trigger phrase ('Use when' or 'Use for'),
   and a description <= 1024 chars.

Run: python3 scripts/test_skill_refs.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
CORE_SKILLS = KIT_ROOT / "core" / "skills"
CORE_REFS = KIT_ROOT / "core" / "references"
CORE_TEMPLATES = KIT_ROOT / "core" / "templates"

RETIRED_SKILLS = {
    "design-driven-development",
    "module-code-review",
    "daily-standup",
    "jira-ticket",
    "module-codebase-inventory",
    "review",
    "implement",
    "check-migrations",
}

# (Marker phrase, allowed relative paths)
BLOCK_OWNERS = [
    (
        "### 🎯 Proposed Strategy (RFC)",
        {"core/skills/pm/SKILL.md"},
        "Upfront 'Go' Gate RFC template must only be defined in pm/SKILL.md",
    ),
    (
        "### When to Rotate (Threshold Triggers)",
        {"core/skills/herdr-protocol/SKILL.md"},
        "Lead context rotation thresholds must only be defined in herdr-protocol/SKILL.md",
    ),
    (
        "Currently, <what the user can't do / the problem>.",
        {"core/references/story-format.md"},
        "House story format body must only be defined in core/references/story-format.md",
    ),
    (
        "### Worktree Removal",
        {"core/skills/sync-branch/SKILL.md"},
        "Safe worktree removal checklist must only be defined in sync-branch/SKILL.md",
    ),
    (
        "### Worker Teardown",
        {"core/skills/herdr-protocol/SKILL.md"},
        "Worker teardown loop must only be defined in herdr-protocol/SKILL.md",
    ),
]


def check_no_retired_skills() -> list[str]:
    errors = []
    for retired in RETIRED_SKILLS:
        if (CORE_SKILLS / retired).exists():
            errors.append(f"Retired skill directory exists: core/skills/{retired}")
    return errors


def check_block_leakage() -> list[str]:
    errors = []
    all_files = list(CORE_SKILLS.rglob("*.md")) + list(CORE_REFS.rglob("*.md"))
    for marker, allowed, msg in BLOCK_OWNERS:
        for file in all_files:
            rel = str(file.relative_to(KIT_ROOT))
            if rel in allowed:
                continue
            try:
                content = file.read_text(encoding="utf-8")
            except OSError:
                continue
            if marker in content:
                errors.append(f"{rel}: contains forbidden restated block '{marker}'. {msg}")
    return errors


def check_templates() -> list[str]:
    errors = []
    for name in ("developer", "reviewer", "qa"):
        path = CORE_TEMPLATES / f"{name}.md"
        if not path.exists():
            errors.append(f"core/templates/{name}.md: missing template file")
        elif not re.search(r"^## Output format\s*$", path.read_text(encoding="utf-8"), re.MULTILINE):
            errors.append(f"core/templates/{name}.md: missing '## Output format' heading")
    for path in sorted(CORE_TEMPLATES.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        # shortcut: only exact backticked retired names are caught, upgrade to resolving every backticked skill token if typos slip through
        for retired in sorted(RETIRED_SKILLS):
            if f"`{retired}`" in text:
                errors.append(f"core/templates/{path.name}: references retired skill `{retired}`")
    return errors


def check_skill_frontmatters() -> list[str]:
    errors = []
    for skill_dir in sorted(CORE_SKILLS.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            errors.append(f"Missing SKILL.md in {skill_dir.name}")
            continue
        try:
            text = skill_file.read_text(encoding="utf-8")
        except OSError as e:
            errors.append(f"Could not read {skill_file}: {e}")
            continue

        fm_match = re.search(r"^---\n(.*?)\n---", text, re.DOTALL)
        if not fm_match:
            errors.append(f"{skill_dir.name}: missing YAML frontmatter delimiters (---)")
            continue
        fm = fm_match.group(1)

        name_match = re.search(r"^name:\s*([a-zA-Z0-9_-]+)", fm, re.MULTILINE)
        if not name_match or name_match.group(1) != skill_dir.name:
            errors.append(f"{skill_dir.name}: frontmatter name mismatch or missing")

        desc_match = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
        if not desc_match:
            errors.append(f"{skill_dir.name}: missing description")
            continue
        desc = desc_match.group(1).strip()
        if len(desc) > 1024:
            errors.append(f"{skill_dir.name}: description exceeds 1024 characters ({len(desc)})")
        if "use when" not in desc.lower() and "use for" not in desc.lower():
            errors.append(f"{skill_dir.name}: description lacks trigger phrase ('Use when' or 'Use for')")

    return errors


def main() -> int:
    errors = []
    errors.extend(check_no_retired_skills())
    errors.extend(check_block_leakage())
    errors.extend(check_templates())
    errors.extend(check_skill_frontmatters())

    if errors:
        print(f"FAILED: {len(errors)} skill reference lint error(s):")
        for err in errors:
            print(f"  ❌ {err}")
        return 1

    print("skill reference lint: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
