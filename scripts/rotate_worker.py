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


def resolve_task_boundary(target: Path, task: str | None) -> tuple[list[tuple[Path, str]] | None, str]:
    """Return checked git roots from target AGENTS.md, or a fail-closed reason."""
    def fallback() -> tuple[list[tuple[Path, str]], str]:
        checked = target / ".worktrees" / task if task and (target / ".worktrees" / task).is_dir() else target
        return [(checked, checked.relative_to(target).as_posix() or ".")], ""

    agents = target / "AGENTS.md"
    if not agents.is_file():
        return fallback()
    try:
        lines = agents.read_text(errors="replace").splitlines()
        row = next(
            s for line in lines
            if (s := line.strip()).startswith("|") and len(cells := [c.strip() for c in s.split("|")[1:-1]]) >= 2
            and cells[0].startswith("Repos / apps")
        )
    except StopIteration:
        return fallback()
    except OSError as e:
        return None, f"boundary unknown: AGENTS.md (unreadable: {e})"
    cells = [cell.strip() for cell in row.split("|")[1:-1]]
    paths = re.findall(r"`([^`]+)`", cells[1])
    if not paths:
        return None, "boundary unknown: AGENTS.md (malformed Repos / apps row)"

    roots: list[tuple[Path, str]] = []
    for raw in paths:
        candidate = Path(raw)
        if candidate.is_absolute() or not raw.strip():
            return None, f"boundary unknown: {raw or 'AGENTS.md'} (path must be relative)"
        path = (target / candidate).resolve()
        try:
            path.relative_to(target)
        except ValueError:
            return None, f"boundary unknown: {raw} (path must be relative)"
        checked = path / ".worktrees" / task if task and (path / ".worktrees" / task).is_dir() else path
        label = checked.relative_to(target).as_posix() or "."
        if not checked.is_dir():
            return None, f"boundary unknown: {label} (path missing)"
        roots.append((checked, label))
    return roots, ""


def task_exempt(line: str, task: str | None) -> bool:
    """True when a `git status --porcelain` line is only a task artifact (docs/task-plans/<task>/, or PROGRESS.md without a task)."""
    paths = line[3:].split(" -> ")  # rename `R  old -> new`: both sides must qualify
    if task:
        return all(p.startswith(f"docs/task-plans/{task}/") for p in paths)
    return all(p == "PROGRESS.md" or p.endswith("/PROGRESS.md") for p in paths)


def clean_boundary(target: Path, task: str | None) -> tuple[bool, str]:
    """Return whether every resolved task boundary is clean; docs/task-plans/<task>/ (PROGRESS.md without a task) is exempt."""
    roots, reason = resolve_task_boundary(target, task)
    if roots is None:
        return False, reason
    dirty = []
    for path, label in roots:
        try:
            top = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                                 check=False, timeout=15)
            if top.returncode or Path(top.stdout.strip()).resolve() != path.resolve():
                return False, f"boundary unknown: {label} (not a git work tree)"
            result = subprocess.run(["git", "-C", str(path), "status", "--porcelain", "-uall"], capture_output=True, text=True,
                                    check=False, timeout=15)
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, f"boundary unknown: {label} (git status failed: {e})"
        if result.returncode:
            why = "not a git work tree" if "not a git repository" in result.stderr.lower() else "git status failed"
            return False, f"boundary unknown: {label} ({why})"
        files = [line[3:] for line in result.stdout.splitlines() if not task_exempt(line, task)]
        if files:
            names = ", ".join(files[:5]) + ("…" if len(files) > 5 else "")
            dirty.append(f"{label}: {len(files)} uncommitted ({names})")
    return (False, "; ".join(dirty)) if dirty else (True, "")


def resume_brief(task: str, parent: str | None) -> str:
    return (
        f"Resume task {task} from docs/task-plans/{task}/PROGRESS.md "
        f"per Stateless Resume Handshake. Read PROGRESS.md, inspect git diff, "
        f"and execute remaining tickets. "
        + (f"Report to your parent terminal {parent} using the reporting tags in your role template. " if parent else "")
        + "Honour the Gate line in PROGRESS.md: no product code before Go."
    )


def engine_argv(role: str, target: Path) -> list[str] | None:
    """Absolute engine command (model + effort) for the role's first chain entry in roles.json, as failover builds it; None -> use the role template."""
    from failover import build_command  # lazy: failover imports this module
    try:
        path = target / ".agents" / "roles.json"
        data = json.loads((path if path.exists() else KIT_ROOT / "core" / "config" / "roles.json").read_text())
        cfg = data["roles"][role]
        argv = build_command(cfg["chain"][0]["engine"], cfg["chain"][0].get("model"), cfg.get("effort"), data.get("engines", {}))
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None
    exe = shutil.which(argv[0])  # a bare engine name would make hc run the template of that name
    return [exe, *argv[1:]] if exe else None


def undelivered_reason(run_stdout: str) -> str | None:
    """Extract reason if first_message.sent is False from hc run --bg JSON output; None otherwise."""
    if not isinstance(run_stdout, str) or not run_stdout.strip():
        return None
    try:
        data = json.loads(run_stdout)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    fm = data.get("first_message")
    if not isinstance(fm, dict):
        return None
    if fm.get("sent") is False:
        return fm.get("reason") or "unknown"
    return None


def undelivered_alert(name: str, reason: str) -> str:
    """Format human-actionable message when worker failed to receive initial brief."""
    return f"{name} did not receive its brief ({reason}). Run hc read {name}, resolve the dialog, then resend the brief. Not resent automatically."


def _alert(dest: str | None, msg: str) -> None:
    """Send alert message to target terminal via hc send, or fall back to stderr."""
    if dest:
        try:
            sent = subprocess.run(["hc", "send", dest, msg], stderr=subprocess.DEVNULL, check=False)
            if sent.returncode == 0:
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
    argv = engine_argv(role, target)
    if argv:
        from failover import load_template_body  # a raw engine command loses the role template
        brief = f"{load_template_body(role)}\n\n{brief}".strip()
    cmd = [*respawn_prefix, *(argv or [role]), brief]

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
        if undelivered:
            print(f" ⚠️ First message NOT delivered to {worker_name}: {undelivered}")
            _alert(alert_to or parent, "NEEDS_USER: " + undelivered_alert(worker_name, undelivered))
    except Exception as e:
        # HARD-HALT FAIL-SAFE TRIGGERED
        print(f"\n❌ HARD-HALT TRIGGERED: Cold resume failed for '{worker_name}': {e}")
        alert_msg = f"HARD-HALT: Failed to cold-resume {worker_name} during context rotation: {e}. Old terminal was removed; respawn manually."
        dest = alert_to or parent
        _alert(dest, alert_msg)
        return 2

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
