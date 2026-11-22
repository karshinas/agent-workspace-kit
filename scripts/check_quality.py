#!/usr/bin/env python3
"""Pre-Rotation Quality Gate checker for agent-workspace-kit.

Usage:
  python3 scripts/check_quality.py <task> [--target <dir>] [--json]
  agentkit check-quality <task> [--target <dir>] [--json]

Executes the 4-point Pre-Rotation Quality Gate:
1. Gate 1 (Project checks pass): Runs check commands from AGENTS.md.
2. Gate 2 (Clean working tree): Verifies working tree is clean (only docs/task-plans/<task>/ permitted).
3. Gate 3 (Scope isolation): Verifies feature/<task> branch or .worktrees/<task> cwd, and no cross-task file modifications.
4. Gate 4 (Commit hygiene): Ensures all commits follow Conventional Commits and none authored by lead/pm.

Exits 0 if all 4 gates pass, 1 if any gate fails.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CONVENTIONAL_COMMIT_RE = re.compile(
    r"^(feat|fix|chore|docs|test|refactor|style|perf|ci|build)(\([^\)]+\))?(!)?: .+$"
)
LEAD_PM_AUTHOR_RE = re.compile(r"^(lead|pm|supervisor)([-_].*)?$", re.IGNORECASE)


def extract_agents_fact(agents_md_path: Path, fact_name: str) -> str | None:
    """Extract a single fact value from AGENTS.md table."""
    if not agents_md_path.is_file():
        return None
    try:
        text = agents_md_path.read_text(encoding="utf-8")
    except OSError:
        return None

    pattern = rf"\|\s*{re.escape(fact_name)}[^|]*\|\s*`?([^`|\n]+)`?\s*\|"
    m = re.search(pattern, text)
    if not m:
        return None
    val = m.group(1).strip()
    if val and val not in ("_fill in_", "none", "-", "undefined"):
        return val
    return None


def resolve_base_ref(git_dir: Path, base_name: str | None) -> str | None:
    """Find a valid git ref for base branch comparison."""
    candidates = []
    if base_name:
        candidates.extend([base_name, f"origin/{base_name}"])
    candidates.extend(["origin/master", "master", "origin/main", "main", "origin/HEAD"])

    for candidate in candidates:
        try:
            res = subprocess.run(
                ["git", "-C", str(git_dir), "rev-parse", "--verify", candidate],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode == 0:
                return candidate
        except OSError:
            pass
    return None


def check_gate1_checks(target: Path, worktree: Path) -> dict:
    """Gate 1: Project checks pass."""
    # Look for AGENTS.md in worktree or target
    agents_path = worktree / "AGENTS.md" if (worktree / "AGENTS.md").exists() else target / "AGENTS.md"
    check_cmd = extract_agents_fact(agents_path, "Check commands (must pass before any commit)")

    if not check_cmd:
        # Fallback check in package.json
        pkg_json = worktree / "package.json"
        if pkg_json.exists():
            try:
                pkg_data = json.loads(pkg_json.read_text())
                scripts = pkg_data.get("scripts", {})
                if "test" in scripts:
                    check_cmd = "npm test"
            except (OSError, ValueError):
                pass

    if not check_cmd:
        return {
            "name": "Project checks pass",
            "passed": True,
            "command": None,
            "details": "No check commands configured in AGENTS.md; skipped.",
        }

    try:
        proc = subprocess.run(
            check_cmd,
            shell=True,
            cwd=str(worktree),
            capture_output=True,
            text=True,
            timeout=300,
        )
        passed = proc.returncode == 0
        details = (
            f"Command exited {proc.returncode}."
            if passed
            else f"Command failed with exit code {proc.returncode}.\nOutput: {(proc.stdout + proc.stderr).strip()[-500:]}"
        )
        return {
            "name": "Project checks pass",
            "passed": passed,
            "command": check_cmd,
            "exit_code": proc.returncode,
            "details": details,
        }
    except subprocess.TimeoutExpired:
        return {
            "name": "Project checks pass",
            "passed": False,
            "command": check_cmd,
            "details": "Check command timed out after 300 seconds.",
        }
    except Exception as exc:
        return {
            "name": "Project checks pass",
            "passed": False,
            "command": check_cmd,
            "details": f"Error running check command: {exc}",
        }


def check_gate2_clean_tree(worktree: Path, task: str) -> dict:
    """Gate 2: Clean working tree (only docs/task-plans/<task>/ permitted)."""
    try:
        out = subprocess.check_output(
            ["git", "-C", str(worktree), "status", "--porcelain", "-u"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception as exc:
        return {
            "name": "Clean working tree",
            "passed": False,
            "details": f"Failed to execute git status: {exc}",
        }

    if not out:
        return {
            "name": "Clean working tree",
            "passed": True,
            "details": "Working tree is completely clean.",
        }

    permitted_prefix = f"docs/task-plans/{task}/"
    uncommitted_code_files = []

    for line in out.splitlines():
        if len(line) < 4:
            continue
        file_path = line[3:].strip()
        if " -> " in file_path:
            file_path = file_path.split(" -> ")[1].strip()

        # Check if file is within permitted prefix
        normalized = file_path.replace("\\", "/")
        if normalized.endswith("/"):
            # Check if all files in this directory belong to permitted prefix
            disk_dir = worktree / normalized
            if disk_dir.is_dir():
                sub_files = [p for p in disk_dir.rglob("*") if p.is_file()]
                if sub_files and all(str(p.relative_to(worktree)).replace("\\", "/").startswith(permitted_prefix) for p in sub_files):
                    continue
            uncommitted_code_files.append(file_path)
        elif not normalized.startswith(permitted_prefix):
            uncommitted_code_files.append(file_path)

    if uncommitted_code_files:
        return {
            "name": "Clean working tree",
            "passed": False,
            "uncommitted_files": uncommitted_code_files,
            "details": f"Uncommitted codebase changes detected ({len(uncommitted_code_files)} files): {', '.join(uncommitted_code_files[:5])}",
        }

    return {
        "name": "Clean working tree",
        "passed": True,
        "details": f"Working tree clean (only permitted task artifacts under {permitted_prefix}).",
    }


def check_gate3_scope_isolation(worktree: Path, task: str, base_ref: str | None) -> dict:
    """Gate 3: Scope isolation (feature branch or worktree cwd, and allowable modified paths)."""
    # 1. Verify branch or worktree path
    try:
        branch = subprocess.check_output(
            ["git", "-C", str(worktree), "rev-parse", "--abbrev-ref", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        branch = "unknown"

    in_worktree = f".worktrees/{task}" in str(worktree.resolve()).replace("\\", "/")
    expected_branch = f"feature/{task}"
    branch_ok = (branch == expected_branch) or (branch == task) or in_worktree

    if not branch_ok:
        return {
            "name": "Scope isolation",
            "passed": False,
            "branch": branch,
            "in_worktree": in_worktree,
            "details": f"Not on expected branch '{expected_branch}' (current: '{branch}') and not inside .worktrees/{task}.",
        }

    # 2. Check modified files since base branch
    out_of_scope_files = []
    if base_ref:
        try:
            diff_proc = subprocess.run(
                ["git", "-C", str(worktree), "diff", "--name-only", f"{base_ref}...HEAD"],
                capture_output=True,
                text=True,
                check=False,
            )
            if diff_proc.returncode == 0:
                modified_files = [f.strip() for f in diff_proc.stdout.splitlines() if f.strip()]
                for f in modified_files:
                    norm = f.replace("\\", "/")
                    # Check forbidden patterns: other task plans or other worktrees
                    if norm.startswith("docs/task-plans/") and not norm.startswith(f"docs/task-plans/{task}/"):
                        out_of_scope_files.append(f)
                    elif norm.startswith(".worktrees/") and not norm.startswith(f".worktrees/{task}/"):
                        out_of_scope_files.append(f)
        except Exception:
            pass

    if out_of_scope_files:
        return {
            "name": "Scope isolation",
            "passed": False,
            "branch": branch,
            "in_worktree": in_worktree,
            "out_of_scope_files": out_of_scope_files,
            "details": f"Cross-task files modified ({len(out_of_scope_files)} files): {', '.join(out_of_scope_files[:5])}",
        }

    return {
        "name": "Scope isolation",
        "passed": True,
        "branch": branch,
        "in_worktree": in_worktree,
        "details": f"Scope isolated: branch '{branch}', worktree '{worktree.name}', no cross-task modifications.",
    }


def check_gate4_commit_hygiene(worktree: Path, base_ref: str | None) -> dict:
    """Gate 4: Commit hygiene (Conventional Commits and author attribution)."""
    if not base_ref:
        return {
            "name": "Commit hygiene",
            "passed": True,
            "details": "Base reference could not be resolved; commit hygiene check skipped.",
        }

    try:
        proc = subprocess.run(
            ["git", "-C", str(worktree), "log", f"{base_ref}..HEAD", "--pretty=format:%h%x09%an%x09%ae%x09%s"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return {
                "name": "Commit hygiene",
                "passed": True,
                "details": f"Could not inspect git log ({base_ref}..HEAD); skipped.",
            }
        lines = [l.strip() for l in proc.stdout.splitlines() if l.strip()]
    except Exception as exc:
        return {
            "name": "Commit hygiene",
            "passed": False,
            "details": f"Error inspecting git log: {exc}",
        }

    if not lines:
        return {
            "name": "Commit hygiene",
            "passed": True,
            "details": f"No commits between {base_ref} and HEAD.",
        }

    invalid_formats = []
    author_violations = []

    for line in lines:
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        sha, author_name, author_email, subject = parts[0], parts[1], parts[2], parts[3]

        # Allow merge commits
        if subject.startswith("Merge branch ") or subject.startswith("Merge pull request "):
            continue

        # Check Conventional Commits format
        if not CONVENTIONAL_COMMIT_RE.match(subject):
            invalid_formats.append(f"{sha}: '{subject}'")

        # Check author attribution (Leads and PMs must not author code commits directly)
        author_check = f"{author_name} {author_email}".strip()
        if LEAD_PM_AUTHOR_RE.search(author_name) or "lead-" in author_check.lower() or "pm-" in author_check.lower() or "sup-" in author_check.lower():
            author_violations.append(f"{sha}: authored by '{author_name} <{author_email}>'")

    violations = []
    if invalid_formats:
        violations.append(f"Non-conventional commits ({len(invalid_formats)}): {'; '.join(invalid_formats[:3])}")
    if author_violations:
        violations.append(f"Lead/PM direct implementation commits ({len(author_violations)}): {'; '.join(author_violations[:3])}")

    if violations:
        return {
            "name": "Commit hygiene",
            "passed": False,
            "invalid_commits": invalid_formats,
            "author_violations": author_violations,
            "details": " | ".join(violations),
        }

    return {
        "name": "Commit hygiene",
        "passed": True,
        "details": f"All {len(lines)} commit(s) follow Conventional Commits with valid worker attribution.",
    }


def check_quality(task: str, target: Path = Path(".")) -> dict:
    """Execute all 4 Pre-Rotation Quality Gates and return structured audit results."""
    target_path = Path(target).resolve()
    wt_candidate = target_path / ".worktrees" / task
    worktree = wt_candidate if wt_candidate.is_dir() else target_path

    # Extract base branch from AGENTS.md
    agents_path = worktree / "AGENTS.md" if (worktree / "AGENTS.md").exists() else target_path / "AGENTS.md"
    base_name = extract_agents_fact(agents_path, "Base branch (PRs target it, features branch from it)")
    base_ref = resolve_base_ref(worktree, base_name)

    g1 = check_gate1_checks(target_path, worktree)
    g2 = check_gate2_clean_tree(worktree, task)
    g3 = check_gate3_scope_isolation(worktree, task, base_ref)
    g4 = check_gate4_commit_hygiene(worktree, base_ref)

    gates = {
        "gate1_checks": g1,
        "gate2_clean_tree": g2,
        "gate3_scope_isolation": g3,
        "gate4_commit_hygiene": g4,
    }

    all_passed = all(g["passed"] for g in gates.values())
    failed_names = [f"Gate {i+1} ({g['name']})" for i, g in enumerate(gates.values()) if not g["passed"]]

    summary = (
        "All 4 pre-rotation quality gates passed."
        if all_passed
        else f"Quality gate audit failed: {', '.join(failed_names)}."
    )

    return {
        "task": task,
        "passed": all_passed,
        "worktree": str(worktree),
        "base_ref": base_ref,
        "gates": gates,
        "summary": summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("task", help="task name or slug")
    parser.add_argument("--target", default=".", help="workspace root directory (default: current)")
    parser.add_argument("--json", action="store_true", help="output JSON result")

    args = parser.parse_args()
    target_dir = Path(args.target).resolve()

    result = check_quality(task=args.task, target=target_dir)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"\n=== Pre-Rotation Quality Gate Audit: {result['task']} ===")
        for key, gate in result["gates"].items():
            status = "PASS" if gate["passed"] else "FAIL"
            print(f"[{status}] {gate['name']}")
            print(f"       {gate['details']}")
        print("=" * 48)
        if result["passed"]:
            print("Result: APPROVED (All 4 gates passed)\n")
        else:
            print("Result: REFUSED (Quality gates failed)\n")

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
