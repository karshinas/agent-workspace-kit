#!/usr/bin/env python3
"""Herdr worker failover utility for agent-workspace-kit.

Usage:
  python3 scripts/failover.py <worker-name> [--role <role>] [--target <dir>] [--to <engine>] [--dry-run]
  agentkit failover <worker-name>

Switches a stalled or quota-limited Herdr worker to the next available engine in its role's failover chain.

Exit codes: 0 done · 1 config/environment error (nothing killed) · 2 chain exhausted · 3 hc run failed (old worker removed)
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rotate_worker import _alert, read_terminal, undelivered_alert, undelivered_reason  # noqa: E402

KIT_ROOT = Path(__file__).resolve().parent.parent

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


def terminal_command(data: dict | None) -> str:
    """Command line of a terminal from `hc get --json` (`argv` list; older keys as fallback)."""
    data = data or {}
    argv = data.get("argv")
    if isinstance(argv, list) and argv:
        return " ".join(str(a) for a in argv)
    return data.get("command") or data.get("program") or ""


def terminal_program(data: dict | None) -> str:
    """Basename of the program a terminal runs: argv[0], or the first word of `sh -c "<cmd>"` (templates)."""
    data = data or {}
    argv = data.get("argv")
    if not (isinstance(argv, list) and argv):
        argv = (data.get("command") or data.get("program") or "").split()
    if len(argv) >= 3 and Path(str(argv[0])).name in ("sh", "bash") and argv[1] == "-c":
        argv = str(argv[2]).split()
    return Path(str(argv[0])).name if argv else ""


def get_worker_command(worker_name: str) -> str | None:
    data = read_terminal(worker_name)
    return terminal_command(data) if data is not None else None


def load_template_body(role: str) -> str:
    """Role template without its YAML frontmatter: user's herdr-core copy first, then the kit's."""
    for d in (Path.home() / ".config" / "herdr-core" / "templates", KIT_ROOT / "core" / "templates"):
        f = d / f"{role}.md"
        if f.is_file():
            text = re.sub(r"\A---\n.*?\n---\n", "", f.read_text(), count=1, flags=re.S)
            return text.strip()
    return ""


def build_command(engine_name: str, model: str | None, effort: str | None, engines_cfg: dict) -> list[str]:
    cfg = engines_cfg.get(engine_name, {})
    binary = cfg.get("bin", engine_name)
    cmd = [binary, *cfg.get("base_flags", [])]
    if model and cfg.get("model_flag"):
        cmd.extend([cfg["model_flag"], model])
    if effort and cfg.get("effort_flag"):
        flag = cfg["effort_flag"]
        cmd.extend(shlex.split(flag.replace("{effort}", effort)) if "{effort}" in flag else [flag, effort])
    if cfg.get("prompt_flag"):  # agy reads its prompt only via -i, not a bare argument
        cmd.append(cfg["prompt_flag"])
    return cmd


def execute_failover(
    worker_name: str,
    target: Path,
    explicit_role: str | None = None,
    to_engine: str | None = None,
    dry_run: bool = False,
    task_brief: str | None = None,
    explicit_task: str | None = None,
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
    if not available_bins:
        bins = ", ".join(cfg.get("bin", name) for name, cfg in engines_cfg.items())
        print(f"Error: none of the configured engine binaries ({bins}) is on PATH.")
        return 1

    # Detect current engine
    old = read_terminal(worker_name)
    prog = terminal_program(old)
    current_engine = next((n for n, c in engines_cfg.items() if Path(c.get("bin", n)).name == prog), None)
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
            if eng in available_bins:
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
    # absolute path: a bare `claude`/`codex`/`antigravity` would make hc run the template of that name
    resolved = shutil.which(cmd_parts[0])
    if not resolved:
        print(f"Error: engine binary '{cmd_parts[0]}' not found on PATH; refusing to dispatch a bare name.")
        return 1
    cmd_parts[0] = resolved
    cmd_str = shlex.join(cmd_parts)

    default_brief = (
        f"Resume {worker_name} per docs/task-plans/. Inspect git status and git diff for work done so far. "
        f"Follow herdr-protocol and write handoff-{worker_name}.md."
    )
    brief = task_brief or default_brief
    template = load_template_body(role)  # a raw engine command loses the role template
    if template:
        brief = f"{template}\n\n{brief}"

    # Same identity rules as rotate_worker: keep parent/cwd/labels; null parent -> --no-parent
    old_labels = (old or {}).get("labels") or {}
    parent = (old.get("parent") or None) if old is not None else (os.environ.get("HC_TERMINAL_ID") or None)
    labels = {"task": explicit_task or old_labels.get("task"), "role": explicit_role or old_labels.get("role") or role}
    prefix = ["hc", "run", "--bg", "--name", worker_name]
    if parent:
        prefix += ["--parent", parent]
    elif old is not None:
        prefix += ["--no-parent"]
    if old is not None and old.get("die_with_parent") is False:
        prefix += ["--outlive-parent"]
    prefix += ["--cwd", (old or {}).get("cwd") or str(target)]
    for k, v in labels.items():
        if v:
            prefix += ["--label", f"{k}={v}"]
    dispatch_cmd = [*prefix, *cmd_parts, brief]

    print(f"\n[Failover] Worker '{worker_name}' (Role: {role})")
    print(f"  Current engine : {current_engine}")
    print(f"  Fallback engine: {next_engine} (model: {next_model or 'default'})")
    print(f"  Command        : {shlex.join(dispatch_cmd[:-1])} <brief>")

    if dry_run:
        print("  Dry-run active; no processes changed.")
        return 0

    if shutil.which("hc"):
        print(f"  Stopping previous worker '{worker_name}'...")
        subprocess.run(["hc", "kill", worker_name], capture_output=True)
        subprocess.run(["hc", "rm", worker_name], capture_output=True)

        print(f"  Spawning fallback worker '{worker_name}' on {next_engine}...")
        res = subprocess.run(dispatch_cmd, capture_output=True, text=True)
        if res.returncode == 0:
            print(f"  ✓ Failover complete. Worker {worker_name} running on {next_engine}.")
            if reason := undelivered_reason(res.stdout):
                print(f"  ⚠️ First message NOT delivered to {worker_name}: {reason}")
                _alert(parent, "NEEDS_USER: " + undelivered_alert(worker_name, reason))
            return 0
        else:
            print(f"Error: hc run failed (rc {res.returncode}) spawning {worker_name} on {next_engine}: "
                  f"{res.stderr.strip()}; the old worker was already removed.")
            return 3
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
    parser.add_argument("--task", default=None, help="task name for the respawned worker's task label")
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
        explicit_task=args.task,
    )
    sys.exit(code)


if __name__ == "__main__":
    main()
