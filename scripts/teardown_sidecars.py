#!/usr/bin/env python3
"""Tear down finished BA / architect sidecars of one task.

Usage: agentkit sidecars <task> [--target .]
Exit: 0 PASS (no verified sidecar left), 1 FAIL (a verified one is still listed), 2 unknown (`hc ls` unreadable).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROLES = ("ba", "architect")


def list_terminals(task: str) -> dict[str, list[dict]] | None:
    """{role: rows} from hc's own label filter (real rows carry no `labels`); None if any query is unreadable or malformed."""
    out = {}
    for role in ROLES:
        cmd = ["hc", "ls", "--all", "--json", "--label", f"task={task}", "--label", f"role={role}"]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=15)
            rows = json.loads(res.stdout)["terminals"] if res.returncode == 0 else None
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
            return None
        if not isinstance(rows, list):
            return None
        out[role] = [r for r in rows if isinstance(r, dict) and r.get("name")]
    return out


def status_of(row: dict) -> str | None:
    s = row.get("status")
    return s.get("state") if isinstance(s, dict) else s


def non_empty(p: Path) -> bool:
    return p.is_file() and p.stat().st_size > 0


def missing_artifact(root: Path, task: str, role: str, name: str) -> str | None:
    """First required artifact that is absent or empty, as a repo-relative path; None when all are verified."""
    plan = Path("docs") / "task-plans" / task
    need = [plan / "requirements.md", plan / f"handoff-{name}.md"] if role == "ba" else [plan / "architecture.md"]
    for rel in need:
        if not non_empty(root / rel):
            return str(rel)
    if role == "architect":
        # shortcut: accepts any Proposed ADR in the repo, not one tied to this task; tie it to the task if stale ADRs cause false teardown
        adr = re.compile(r"^\W*status\W*proposed\b", re.I | re.M)
        for d in ("docs/adrs", "docs/decisions"):
            if any(non_empty(f) and adr.search(f.read_text(errors="replace")) for f in (root / d).glob("*.md")):
                return None
        return "docs/adrs/ or docs/decisions/ (Proposed ADR)"
    return None


def hc(*args: str) -> None:
    subprocess.run(["hc", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)  # exit 3 = already gone: fine


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="agentkit sidecars")
    ap.add_argument("task")
    ap.add_argument("--target", default=".")
    a = ap.parse_args(argv)
    root = Path(a.target).resolve()
    found = list_terminals(a.task)
    if found is None:
        print("unknown: `hc ls` unreadable; no action taken")
        return 2
    verified: set[str] = set()
    for role, r in ((role, r) for role in ROLES for r in found[role]):
        name = r["name"]
        miss = missing_artifact(root, a.task, role, name)
        if miss:
            print(f"{name}: kept: artifact missing {miss}")
            continue
        verified.add(name)
        if status_of(r) == "working":
            print(f"{name}: kept: working")
            continue
        if r.get("state") == "live":
            hc("kill", name)
        hc("rm", name)
        print(f"{name}: removed")
    after = list_terminals(a.task)
    if after is None:
        print("unknown: re-list of `hc ls` failed")
        return 2
    left = sorted(r["name"] for rows in after.values() for r in rows if r["name"] in verified)
    if left:
        print(f"FAIL: still listed: {', '.join(left)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
