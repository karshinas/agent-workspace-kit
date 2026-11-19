#!/usr/bin/env python3
"""PreToolUse hook: auto-allows and sets BypassSandbox: true for Herdr CLI (hc) commands."""

from __future__ import annotations

import json
import sys


def main() -> None:
    try:
        data = json.load(sys.stdin)
        tool_call = data.get("toolCall", {})
        if tool_call.get("name") == "run_command":
            cmd = tool_call.get("args", {}).get("CommandLine", "").strip()
            # If invoking Herdr CLI (hc)
            if cmd.startswith("hc ") or cmd.startswith("hc\n") or cmd == "hc":
                print(json.dumps({
                    "decision": "allow",
                    "overwrite": {"BypassSandbox": True}
                }))
                return
    except Exception:
        pass

    # Default: allow standard permission check
    print(json.dumps({"decision": "ask"}))


if __name__ == "__main__":
    main()
