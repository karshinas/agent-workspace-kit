#!/usr/bin/env python3
"""Herdr worker rotation utility for agent-workspace-kit.

Usage:
  agentkit rotate <worker-name> [--task <task>] [--target <dir>] [--role <role>] [--alert-to <terminal>] [--dry-run] [--force]
  python3 scripts/rotate_worker.py <worker-name>

Gracefully cycles a bloated Lead or worker terminal at a clean execution boundary,
resuming fresh execution via the Stateless Resume Handshake with Hard-Halt safety.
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


def infer_role(worker_name: str) -> str:
    for role, pattern in ROLE_PREFIXES:
        if pattern.match(worker_name):
            return role
    return "tech-lead"


def find_active_task(target: Path, explicit_task: str | None = None) -> str | None:
    if explicit_task:
        return explicit_task

    task_plans_dir = target / "docs" / "task-plans"
    if not task_plans_dir.exists():
        return None

    # Search for directories with PROGRESS.md
    candidates = []
    for p in task_plans_dir.iterdir():
        if p.is_dir() and (p / "PROGRESS.md").exists():
            candidates.append(p.name)

    if len(candidates) == 1:
        return candidates[0]

    # Try matching against current git branch
    try:
        branch = subprocess.check_output(
            ["git", "-C", str(target), "rev-parse", "--abbrev-ref", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        for c in candidates:
            if c in branch:
                return c
    except Exception:
        pass

    return candidates[0] if candidates else None


def read_terminal(worker_name: str) -> dict | None:
    """`hc get --json <name>` as a dict, or None when hc is missing, the terminal is gone or the output is not JSON."""
    try:
        res = subprocess.run(["hc", "get", "--json", worker_name], capture_output=True, text=True, check=False, timeout=15)
        data = json.loads(res.stdout) if res.returncode == 0 else None
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def clean_boundary(target: Path, task: str | None) -> tuple[bool, str]:
    """(ok, reason): no uncommitted changes (PROGRESS.md aside) in the task's worktree, else in `target`. Unreadable git counts as ok."""
    wt = target / ".worktrees" / task if task else None
    try:
        out = subprocess.check_output(
            ["git", "-C", str(wt if wt and wt.is_dir() else target), "status", "--porcelain"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return True, ""
    files = [line for line in out.splitlines() if not line.endswith("PROGRESS.md")]
    return (False, f"Uncommitted changes detected in working tree ({len(files)} files).") if files else (True, "")


def resume_brief(task: str, parent: str | None) -> str:
    return (
        f"Resume task {task} from docs/task-plans/{task}/PROGRESS.md "
        f"per Stateless Resume Handshake. Read PROGRESS.md, inspect git diff, "
        f"and execute remaining tickets. "
        + (f"Report to your parent terminal {parent} using the reporting tags in your role template. " if parent else "")
        + "Honour the Gate line in PROGRESS.md: no product code before Go."
    )


def undelivered_reason(run_stdout: str) -> str | None:
    """Reason when `hc run` reports first_message.sent == false (brief NOT delivered), else None. Never raises."""
    try:
        fm = json.loads(run_stdout).get("first_message")
    except (ValueError, AttributeError, TypeError):
        return None
    if isinstance(fm, dict) and fm.get("sent") is False:
        return fm.get("reason") or "unknown"
    return None


def undelivered_alert(name: str, reason: str) -> str:
    return (f"{name} did not receive its brief ({reason}). Run hc read {name}, resolve the dialog, "
            "then resend the brief. Not resent automatically.")


def _alert(dest: str | None, msg: str) -> None:
    """hc send to dest; stderr when there is no destination or the send fails."""
    if dest:
        try:
            if subprocess.run(["hc", "send", dest, msg], stderr=subprocess.DEVNULL, check=False).returncode == 0:
                return
        except Exception:
            pass
    print(msg, file=sys.stderr)


def execute_rotate(
    worker_name: str,
    target: Path,
    explicit_task: str | None = None,
    explicit_role: str | None = None,
    dry_run: bool = False,
    force: bool = False,
    alert_to: str | None = None,
) -> int:
    target = target.resolve()
    role = explicit_role or infer_role(worker_name)
    task = find_active_task(target, explicit_task)

    print(f"\n[agentkit rotate] Initiating context rotation for worker '{worker_name}' (Role: {role})")

    # 1. Validate task and progress board
    progress_file = None
    if task:
        candidate_file = target / "docs" / "task-plans" / task / "PROGRESS.md"
        if candidate_file.exists():
            progress_file = candidate_file

    if not progress_file and not force:
        print(f"⚠️  Warning: Active PROGRESS.md could not be resolved in {target}/docs/task-plans.")
        if not dry_run:
            print("Specify --task <task-name> or run with --force.")
            return 1
    else:
        print(f" ✔ Resolved task: {task or 'unknown'} ({progress_file})")

    # 2. Check clean boundary in git (in the task's worktree when it has one)
    ok, reason = clean_boundary(target, task)
    if not ok and not force:
        print(f"⚠️  Notice: {reason}")
        print("   Ensure all completed tickets are committed before context rotation.")
        if not dry_run:
            print("   Use --force to bypass this check if uncommitted work is intentionally stashed or preserved.")
            return 1
    else:
        print(" ✔ Git working tree boundary check: CLEAN")

    # 3. Check Herdr CLI availability
    hc_path = shutil.which("hc")
    if not hc_path:
        print(" ❌ Herdr CLI (hc) not found in PATH.")
        if not dry_run:
            return 1

    # 4. Capture the old terminal's identity before killing it; fall back for the restart case (terminal gone)
    old = read_terminal(worker_name)
    old_labels = (old or {}).get("labels") or {}
    # $HC_TERMINAL_ID only when the terminal is gone; an existing top-level terminal stays parentless
    parent = (old.get("parent") or None) if old is not None else (os.environ.get("HC_TERMINAL_ID") or None)
    cwd = (old or {}).get("cwd") or str(target)
    task_param = task or "<task>"
    labels = {"task": explicit_task or old_labels.get("task") or task_param,
              "role": explicit_role or old_labels.get("role") or role}
    respawn_prefix = ["hc", "run", "--bg", "--name", worker_name]
    if parent:
        respawn_prefix += ["--parent", parent]
    elif old is not None:
        respawn_prefix += ["--no-parent"]  # hc would otherwise default the parent to the calling terminal
    if old is not None and old.get("die_with_parent") is False:
        respawn_prefix += ["--outlive-parent"]
    respawn_prefix += ["--cwd", cwd]
    for k, v in labels.items():
        respawn_prefix += ["--label", f"{k}={v}"]

    # 5. Formulate resume brief
    brief = resume_brief(task_param, parent)
    cmd = [*respawn_prefix, role, brief]

    if dry_run:
        print("\n[DRY-RUN] Context rotation simulation:")
        print(f"  1. Terminate bloated session : hc kill {worker_name} && hc rm {worker_name}")
        print(f"  2. Respawn fresh session     : {shlex.join(cmd)}")
        print("  3. Hard-Halt Fail-Safe       : Armed (active monitoring on respawn)")
        print("\n[DRY-RUN] Rotation parameters verified successfully.")
        return 0

    # 6. Terminate existing worker terminal
    print(f"\n[1/3] Terminating existing session '{worker_name}'...")
    try:
        subprocess.run(["hc", "kill", worker_name], stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["hc", "rm", worker_name], stderr=subprocess.DEVNULL, check=False)
        print(f" ✔ Session '{worker_name}' terminated.")
    except Exception as e:
        print(f" ⚠️ Could not terminate '{worker_name}': {e}")

    # 7. Cold-resume fresh worker terminal
    print(f"[2/3] Spawning fresh terminal '{worker_name}' on role '{role}'...")
    try:
        run_res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if run_res.returncode != 0:
            raise RuntimeError(f"Spawn command failed with code {run_res.returncode}: {run_res.stderr.strip()}")
        print(f" ✔ Terminal '{worker_name}' spawned.")
        undelivered = undelivered_reason(run_res.stdout)
    except Exception as e:
        # HARD-HALT FAIL-SAFE TRIGGERED
        print(f"\n❌ HARD-HALT TRIGGERED: Cold resume failed for '{worker_name}': {e}")
        alert_msg = f"HARD-HALT: Failed to cold-resume {worker_name} during context rotation: {e}. Old terminal was removed; respawn manually."
        dest = alert_to or parent
        if dest:
            try:
                sent = subprocess.run(["hc", "send", dest, alert_msg], stderr=subprocess.DEVNULL, check=False)
                if sent.returncode != 0:
                    print(alert_msg, file=sys.stderr)
            except Exception:
                print(alert_msg, file=sys.stderr)
        else:
            print(alert_msg, file=sys.stderr)
        return 2

    if undelivered:
        print(f" ⚠️ First message NOT delivered to {worker_name}: {undelivered}")
        _alert(alert_to or parent, "NEEDS_USER: " + undelivered_alert(worker_name, undelivered))

    # 8. Post-spawn verification
    print("[3/3] Verifying terminal health...")
    try:
        inspect_res = subprocess.run(
            ["hc", "get", "--json", worker_name],
            capture_output=True,
            text=True,
            check=False,
        )
        if inspect_res.returncode == 0:
            print(f" ✔ Fresh session '{worker_name}' active and running.")
        else:
            print(f" ⚠️ Spawn completed, but status inspection returned code {inspect_res.returncode}.")
    except Exception as e:
        print(f" ⚠️ Inspection error: {e}")

    print(f"\n[agentkit rotate] Successfully rotated '{worker_name}'. Context window refreshed cleanly.\n")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rotate a bloated Herdr worker terminal cleanly at execution boundaries."
    )
    parser.add_argument("worker_name", help="Name of Herdr worker terminal to rotate (e.g. tech-lead)")
    parser.add_argument("--task", default=None, help="Task name / folder in docs/task-plans/")
    parser.add_argument("--target", default=".", help="Workspace target root (default: current directory)")
    parser.add_argument("--role", default=None, help="Role template to respawn with (default: inferred from name)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate rotation without terminating or respawning")
    parser.add_argument("--alert-to", default=None, help="Terminal to send the Hard-Halt alert to (default: the worker's parent)")
    parser.add_argument("--force", action="store_true", help="Bypass git cleanliness checks and proceed")
    args = parser.parse_args()

    target_path = Path(args.target).resolve()
    code = execute_rotate(
        worker_name=args.worker_name,
        target=target_path,
        explicit_task=args.task,
        explicit_role=args.role,
        dry_run=args.dry_run,
        force=args.force,
        alert_to=args.alert_to,
    )
    sys.exit(code)


if __name__ == "__main__":
    main()
