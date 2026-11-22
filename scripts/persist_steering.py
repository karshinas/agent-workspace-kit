#!/usr/bin/env python3
"""Persist human / PM steering directives for an active task.

Usage:
  python3 scripts/persist_steering.py <task> --text "<message>" [--from <sender>] [--target <dir>] [--json]
  agentkit persist-steering <task> --text "<message>" [--from <sender>] [--target <dir>]

Appends incoming steering directives to:
1. docs/task-plans/<task>/steering.jsonl (machine-readable append-only event stream)
2. docs/task-plans/<task>/clarifications.md (human-readable under ## Steering Updates)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def persist_steering(
    task: str,
    text: str,
    sender: str = "pm",
    target: Path = Path("."),
) -> dict:
    """Append a steering event to steering.jsonl and clarifications.md for the given task."""
    target_path = Path(target).resolve()
    task_dir = target_path / "docs" / "task-plans" / task
    task_dir.mkdir(parents=True, exist_ok=True)

    steering_jsonl = task_dir / "steering.jsonl"
    clarifications_md = task_dir / "clarifications.md"

    # 1. Determine next sequence number
    seq = 1
    if steering_jsonl.exists():
        try:
            for line in steering_jsonl.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    if isinstance(data, dict) and "seq" in data:
                        seq = max(seq, int(data["seq"]) + 1)
                    else:
                        seq += 1
                except (ValueError, TypeError):
                    seq += 1
        except OSError:
            seq = 1

    timestamp = datetime.now(timezone.utc).isoformat()
    steering_id = f"S-{seq:02d}"

    event = {
        "timestamp": timestamp,
        "sender": sender,
        "text": text,
        "seq": seq,
        "id": steering_id,
    }

    # 2. Append to steering.jsonl
    with steering_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")

    # 3. Append to clarifications.md under ## Steering Updates
    markdown_entry = f"### [{steering_id}] {timestamp} (from {sender})\n{text.strip()}\n"

    if clarifications_md.exists():
        try:
            content = clarifications_md.read_text(encoding="utf-8")
        except OSError:
            content = ""
    else:
        content = ""

    if not content.strip():
        new_content = (
            f"# Clarifications & Steering — {task}\n\n"
            f"## Steering Updates\n\n"
            f"{markdown_entry}"
        )
    elif "## Steering Updates" in content:
        # If ## Steering Updates header exists, append entry under it
        # If there are subsequent ## headings, insert before the next ## heading, else append
        parts = content.split("## Steering Updates", 1)
        prefix = parts[0] + "## Steering Updates"
        remainder = parts[1]
        next_heading_idx = remainder.find("\n## ")
        if next_heading_idx != -1:
            updates_body = remainder[:next_heading_idx].rstrip()
            after = remainder[next_heading_idx:]
            new_content = f"{prefix}{updates_body}\n\n{markdown_entry}\n{after.lstrip()}"
        else:
            new_content = f"{prefix}{remainder.rstrip()}\n\n{markdown_entry}"
    else:
        new_content = f"{content.rstrip()}\n\n## Steering Updates\n\n{markdown_entry}"

    clarifications_md.write_text(new_content, encoding="utf-8")

    return event


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("task", help="task name or slug")
    parser.add_argument("--text", required=True, help="steering text directive")
    parser.add_argument("--from", "--sender", dest="sender", default="pm", help="sender identifier (default: pm)")
    parser.add_argument("--target", default=".", help="workspace root directory (default: current)")
    parser.add_argument("--json", action="store_true", help="output JSON result")

    args = parser.parse_args()
    target_dir = Path(args.target).resolve()

    event = persist_steering(
        task=args.task,
        text=args.text,
        sender=args.sender,
        target=target_dir,
    )

    if args.json:
        print(json.dumps(event, indent=2))
    else:
        print(f"Persisted steering {event['id']} for task {args.task} (from {args.sender})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
