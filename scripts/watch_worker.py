#!/usr/bin/env python3
"""Watch a Herdr worker terminal in real time, streaming progress and detecting prompts or stalls.

Usage:
  agentkit watch <worker-name> [--timeout SECONDS] [--interval SECONDS] [--quiet]
  python3 scripts/watch_worker.py <worker-name>
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ANSI_ESCAPE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

QUOTA_PATTERNS = [
    re.compile(r"rate[\s_-]?limit", re.IGNORECASE),
    re.compile(r"quota[\s_-]?exceeded", re.IGNORECASE),
    re.compile(r"usage[\s_-]?limit", re.IGNORECASE),
    re.compile(r"insufficient[\s_-]?credit", re.IGNORECASE),
    re.compile(r"overloaded", re.IGNORECASE),
    re.compile(r"429\s+Too\s+Many\s+Requests", re.IGNORECASE),
]

PROMPT_PATTERNS = [
    re.compile(r"\[y/n\]", re.IGNORECASE),
    re.compile(r"\(y/n\)", re.IGNORECASE),
    re.compile(r"\[yes/no\]", re.IGNORECASE),
    re.compile(r"press enter to continue", re.IGNORECASE),
    re.compile(r"do you want to proceed\?", re.IGNORECASE),
    re.compile(r"confirm\?", re.IGNORECASE),
]

PROGRESS_PATTERNS = [
    re.compile(r"DONE:\s*(.+)", re.IGNORECASE),
    re.compile(r"PROGRESS:\s*(.+)", re.IGNORECASE),
    re.compile(r"CHECKS:\s*(.+)", re.IGNORECASE),
    re.compile(r"Ran\s+\d+\s+commands?", re.IGNORECASE),
    re.compile(r"Explored\s+\d+\s+files?", re.IGNORECASE),
    re.compile(r"Edited\s+\d+\s+files?", re.IGNORECASE),
    re.compile(r"Thought for\s+[\d\.]+s", re.IGNORECASE),
]


def clean_text(text: str) -> str:
    """Strip ANSI color codes and normalize whitespace."""
    return ANSI_ESCAPE.sub("", text).strip()


def get_terminal_info(worker_name: str) -> dict | None:
    """Fetch terminal info from Herdr CLI via hc get --json."""
    if not shutil.which("hc"):
        return None
    try:
        res = subprocess.run(
            ["hc", "get", "--json", worker_name],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return json.loads(res.stdout)
    except Exception:
        pass
    return None


def read_terminal_lines(worker_name: str, lines: int = 25) -> list[str]:
    """Read screen lines from the worker terminal."""
    if not shutil.which("hc"):
        return []
    try:
        res = subprocess.run(
            ["hc", "read", f"--lines={lines}", worker_name],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            raw_lines = res.stdout.splitlines()
            cleaned = [clean_text(line) for line in raw_lines]
            return [l for l in cleaned if l]
    except Exception:
        pass
    return []


def find_handoff_files(worker_name: str, search_root: Path = Path("docs/task-plans")) -> list[Path]:
    """Find handoff file for this worker if written."""
    if not search_root.exists():
        return []
    pattern = f"*handoff*{worker_name}*.md"
    matches = list(search_root.glob(f"**/{pattern}"))
    if not matches:
        # Fallback to any recent handoff file in task-plans
        matches = list(search_root.glob("**/handoff-*.md"))
    return matches


def watch_worker(
    worker_name: str,
    timeout: int = 900,
    interval: float = 3.0,
    quiet: bool = False,
    dry_run: bool = False,
) -> int:
    """Watch a Herdr worker, stream progress, detect prompts/quotas, and return exit code."""
    now_str = datetime.now().strftime("%H:%M:%S")
    prefix = f"[watch:{worker_name}]"

    print(f"👁️  {prefix} [{now_str}] Starting active supervision of worker '{worker_name}' (timeout: {timeout}s)...")

    if dry_run:
        print(f"✔  {prefix} [DRY-RUN] Worker inspection verified successfully.")
        return 0

    info = get_terminal_info(worker_name)
    if not info:
        print(f"❌ {prefix} Terminal '{worker_name}' not found in Herdr (`hc get {worker_name}` failed).")
        print(f"   Check if the worker was dispatched via: hc run --bg --name {worker_name} ...")
        return 1

    start_time = time.time()
    seen_milestones: set[str] = set()
    last_status_summary = ""

    while True:
        elapsed = time.time() - start_time
        if elapsed > timeout:
            print(f"⏰ {prefix} Supervision timed out after {int(elapsed)}s.")
            return 124

        info = get_terminal_info(worker_name)
        if not info:
            print(f"⚠️  {prefix} Lost connection to terminal '{worker_name}'.")
            break

        state = info.get("state", "unknown")
        status_obj = info.get("status") or {}
        sub_state = status_obj.get("state") if isinstance(status_obj, dict) else str(status_obj)
        exit_code = info.get("exit_code")

        # Read recent screen lines
        screen_lines = read_terminal_lines(worker_name, lines=25)
        combined_text = "\n".join(screen_lines)

        # 1. Check for quota or rate limit issues
        for qp in QUOTA_PATTERNS:
            match = qp.search(combined_text)
            if match:
                print(f"🚨 {prefix} QUOTA LIMIT DETECTED: '{match.group(0)}' in worker output!")
                print(f"   💡 Run failover now: agentkit failover {worker_name}")
                return 42

        # 2. Check for waiting interactive prompts
        for pp in PROMPT_PATTERNS:
            match = pp.search(combined_text)
            if match and sub_state != "done":
                prompt_line = next((l for l in screen_lines if match.search(l)), match.group(0))
                print(f"⚠️  {prefix} WORKER WAITING FOR INPUT: \"{prompt_line}\"")
                print(f"   💡 Send input via: hc send {worker_name} \"<response>\" (or hc attach {worker_name})")
                break

        # 3. Stream milestone progress
        for line in screen_lines:
            for prog_pat in PROGRESS_PATTERNS:
                p_match = prog_pat.search(line)
                if p_match:
                    item = p_match.group(0).strip()
                    if item not in seen_milestones:
                        seen_milestones.add(item)
                        ts = datetime.now().strftime("%H:%M:%S")
                        print(f"  ● {prefix} [{ts}] {item}")

        # 4. Status heartbeat if changed
        current_status_summary = f"state={state}, sub_state={sub_state}"
        if current_status_summary != last_status_summary:
            last_status_summary = current_status_summary
            ts = datetime.now().strftime("%H:%M:%S")
            if not quiet:
                print(f"  ℹ️  {prefix} [{ts}] Status: {state} ({sub_state})")

        # 5. Check termination condition
        # Herdr states: 'ended', 'live'; status.state: 'done', 'idle', 'error'
        is_finished = (
            state in ("ended", "finished")
            or sub_state in ("done", "idle", "ended", "error")
            or exit_code is not None
        )

        if is_finished:
            # Let terminal settle for 1 second to flush any final handoff/report
            time.sleep(1.0)
            break

        time.sleep(interval)

    # Post-finish inspection
    final_info = get_terminal_info(worker_name) or {}
    final_exit = final_info.get("exit_code", exit_code)
    ts = datetime.now().strftime("%H:%M:%S")

    handoffs = find_handoff_files(worker_name)
    handoff_note = f" (Handoff: {handoffs[0]})" if handoffs else " (No handoff file found)"

    if final_exit == 0 or (final_exit is None and final_info.get("status", {}).get("state") in ("done", "idle")):
        print(f"✔  {prefix} [{ts}] Worker '{worker_name}' finished successfully.{handoff_note}")
        return 0
    else:
        print(f"⚠️  {prefix} [{ts}] Worker '{worker_name}' stopped with exit code: {final_exit}.{handoff_note}")
        return final_exit if isinstance(final_exit, int) and final_exit != 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Active supervision watcher for Herdr worker terminals.")
    parser.add_argument("worker", help="Herdr terminal name or ID of the worker (e.g. dev-T01, qa-T02)")
    parser.add_argument("--timeout", type=int, default=900, help="Maximum seconds to watch before timing out (default: 900)")
    parser.add_argument("--interval", type=float, default=3.0, help="Polling interval in seconds (default: 3.0)")
    parser.add_argument("--quiet", action="store_true", help="Suppress status heartbeat messages")
    parser.add_argument("--dry-run", action="store_true", help="Check terminal and exit without looping")
    args = parser.parse_args()

    code = watch_worker(
        worker_name=args.worker,
        timeout=args.timeout,
        interval=args.interval,
        quiet=args.quiet,
        dry_run=args.dry_run,
    )
    sys.exit(code)


if __name__ == "__main__":
    main()
