#!/usr/bin/env python3
"""Herdr worker failover utility for agent-workspace-kit.

Usage:
  python3 scripts/failover.py <worker-name> [--role <role>] [--target <dir>] [--to <engine>] [--dry-run]
  agentkit failover <worker-name>

Switches a stalled or quota-limited Herdr worker to the next available engine in its role's failover chain.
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

ROLE_PREFIXES = [
    ("tech-lead", re.compile(r"^(tech-lead|lead)([-_].*)?$", re.IGNORECASE)),
    ("developer", re.compile(r"^(dev|developer)([-_].*)?$", re.IGNORECASE)),
    ("reviewer", re.compile(r"^(reviewer|review|rev)([-_].*)?$", re.IGNORECASE)),
    ("qa", re.compile(r"^qa([-_].*)?$", re.IGNORECASE)),
    ("git-sync", re.compile(r"^(git-sync|sync)([-_].*)?$", re.IGNORECASE)),
    ("ticket-analyst", re.compile(r"^(ticket-analyst|analyst)([-_].*)?$", re.IGNORECASE)),
    ("interviewer", re.compile(r"^(interviewer|interview)([-_].*)?$", re.IGNORECASE)),
    ("ba", re.compile(r"^ba([-_].*)?$", re.IGNORECASE)),
    ("architect", re.compile(r"^(architect|arch)([-_].*)?$", re.IGNORECASE)),
    ("pm", re.compile(r"^pm([-_].*)?$", re.IGNORECASE)),
]


def infer_role(worker_name: str) -> str | None:
    for role, pattern in ROLE_PREFIXES:
        if pattern.match(worker_name):
            return role
    return None


def get_worker_command(worker_name: str) -> str | None:
    if not shutil.which("hc"):
        return None
    try:
        res = subprocess.run(["hc", "get", worker_name, "--json"], capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            return data.get("command") or data.get("program") or ""
    except Exception:
        pass
    return None


def build_command(engine_name: str, model: str | None, effort: str | None, engines_cfg: dict) -> list[str]:
    cfg = engines_cfg.get(engine_name, {})
    binary = cfg.get("bin", engine_name)
    cmd = [binary, *cfg.get("base_flags", [])]
    if model and cfg.get("model_flag"):
        cmd.extend([cfg["model_flag"], model])
    if effort and cfg.get("effort_flag"):
        flag = cfg["effort_flag"]
        cmd.extend(shlex.split(flag.replace("{effort}", effort)) if "{effort}" in flag else [flag, effort])
    return cmd


def execute_failover(
    worker_name: str,
    target: Path,
    explicit_role: str | None = None,
    to_engine: str | None = None,
    dry_run: bool = False,
    task_brief: str | None = None,
) -> int:
    roles_path = target / ".agents" / "roles.json"
    if not roles_path.exists():
        kit_root = Path(__file__).resolve().parent.parent
        roles_path = kit_root / "core" / "config" / "roles.json"

    if not roles_path.exists():
        print(f"Error: roles.json not found in {target}/.agents or kit config.")
        return 1

    try:
        roles_data = json.loads(roles_path.read_text())
    except Exception as e:
        print(f"Error reading roles.json: {e}")
        return 1

    role = explicit_role or infer_role(worker_name)
    if not role or role not in roles_data.get("roles", {}):
        print(f"Error: cannot determine valid role for worker '{worker_name}'.")
        print(f"Known roles: {', '.join(roles_data.get('roles', {}).keys())}")
        print("Specify --role <role> explicitly.")
        return 1

    role_cfg = roles_data["roles"][role]
    chain = role_cfg.get("chain", [])
    if not chain:
        print(f"Error: no chain configured for role '{role}'.")
        return 1

    engines_cfg = roles_data.get("engines", {})
    available_bins = {name for name, cfg in engines_cfg.items() if shutil.which(cfg.get("bin", name))}

    # Detect current engine
    current_cmd = get_worker_command(worker_name) or ""
    current_engine = None
    for name, cfg in engines_cfg.items():
        bin_name = cfg.get("bin", name)
        if bin_name in current_cmd or f"/{bin_name}" in current_cmd:
            current_engine = name
            break
    if not current_engine:
        current_engine = chain[0].get("engine")

    # Determine next engine entry
    next_entry = None
    if to_engine:
        next_entry = next((item for item in chain if item.get("engine") == to_engine), None)
        if not next_entry:
            print(f"Error: requested engine '{to_engine}' not in chain for role '{role}'.")
            return 1
    else:
        # Find next entry in chain after current_engine
        current_idx = -1
        for idx, item in enumerate(chain):
            if item.get("engine") == current_engine:
                current_idx = idx
                break
        candidates = chain[current_idx + 1 :] if current_idx >= 0 else chain[1:]
        for candidate in candidates:
            eng = candidate.get("engine")
            if eng in available_bins or not available_bins:
                next_entry = candidate
                break

    if not next_entry:
        print(f"All failover engines for role '{role}' exhausted or unavailable.")
        print(f"Chain: {chain}")
        return 2

    next_engine = next_entry.get("engine")
    next_model = next_entry.get("model")
    effort = role_cfg.get("effort")

    cmd_parts = build_command(next_engine, next_model, effort, engines_cfg)
    cmd_str = shlex.join(cmd_parts)

    default_brief = (
        f"Resume {worker_name} per docs/task-plans/. Inspect git status and git diff for work done so far. "
        f"Follow herdr-protocol and write handoff-{worker_name}.md."
    )
    brief = task_brief or default_brief

    print(f"\n[Failover] Worker '{worker_name}' (Role: {role})")
    print(f"  Current engine : {current_engine}")
    print(f"  Fallback engine: {next_engine} (model: {next_model or 'default'})")
    print(f"  Command        : {cmd_str}")

    if dry_run:
        print("  Dry-run active; no processes changed.")
        return 0

    if shutil.which("hc"):
        print(f"  Stopping previous worker '{worker_name}'...")
        subprocess.run(["hc", "kill", worker_name], capture_output=True)
        subprocess.run(["hc", "rm", worker_name], capture_output=True)

        print(f"  Spawning fallback worker '{worker_name}' on {next_engine}...")
        dispatch_cmd = ["hc", "run", "--bg", "--name", worker_name, *cmd_parts, brief]
        res = subprocess.run(dispatch_cmd, capture_output=True, text=True)
        if res.returncode == 0:
            print(f"  ✓ Failover complete. Worker {worker_name} running on {next_engine}.")
            return 0
        else:
            print(f"  WARNING: hc run failed ({res.returncode}): {res.stderr.strip()}")
            return res.returncode
    else:
        print("  'hc' CLI not found on PATH. Run the following command manually:")
        print(f"  {cmd_str} {shlex.quote(brief)}")
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Fail over a stalled Herdr worker to the next configured engine.")
    parser.add_argument("worker", help="worker name (e.g. dev-T01, tech-lead, reviewer-T02)")
    parser.add_argument("--role", default=None, help="override worker role (e.g. developer, tech-lead)")
    parser.add_argument("--target", default=".", help="project directory (default: current)")
    parser.add_argument("--to", default=None, help="force failover to specific engine (e.g. agy, claude, codex)")
    parser.add_argument("--brief", default=None, help="custom task brief for resumed worker")
    parser.add_argument("--dry-run", action="store_true", help="show failover action without executing")
    args = parser.parse_args()

    code = execute_failover(
        worker_name=args.worker,
        target=Path(args.target).resolve(),
        explicit_role=args.role,
        to_engine=args.to,
        dry_run=args.dry_run,
        task_brief=args.brief,
    )
    sys.exit(code)


if __name__ == "__main__":
    main()
