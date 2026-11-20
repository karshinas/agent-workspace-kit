#!/usr/bin/env python3
"""PreToolUse hook for Antigravity (AGY) and Claude Code.

Enforces:
1. Deny blind `hc wait` commands (mandatory active supervision: use `agentkit watch <worker>`).
2. Ask on `git push`, `gh pr create`, `gh pr merge` (per AGENTS.md rules).
3. Allow and set BypassSandbox: true for other Herdr CLI (`hc`) commands in AGY.
"""

from __future__ import annotations

import json
import re
import sys

# Regexes for gated commands (only match at command invocation boundaries, not inside argument strings)
PREFIX = r"(?:^|[;&|\n`$]\s*|\(\s*)"

HC_WAIT_RE = re.compile(
    PREFIX + r"hc(?:\.exe)?(?:\s+-[^\s]+)*\s+wait(?:\s|$|;)",
    re.IGNORECASE
)
GIT_PUSH_RE = re.compile(
    PREFIX + r"git(?:\.exe)?\s+(?:(?:-[Ccp]\s+(?:'[^']*'|\"[^\"]*\"|[^\s]+)|-[^\s]+|'[^']*'|\"[^\"]*\")\s+)*push(?:\s|$|;)",
    re.IGNORECASE
)
GH_PR_RE = re.compile(
    PREFIX + r"gh(?:\.exe)?\s+pr\s+(?:create|merge)(?:\s|$|;)",
    re.IGNORECASE
)

DENY_REASON_HC_WAIT = (
    "Blind 'hc wait' is blocked. Always use 'agentkit watch <worker>' for active supervision."
)
ASK_REASON_GIT = (
    "Push, PR creation, and merging require explicit user confirmation per AGENTS.md rules."
)


def classify_command(cmd: str) -> str:
    """Classify a shell command string.

    Returns one of: 'deny_wait', 'ask_git', 'allow_hc', 'other'.
    """
    if not cmd:
        return "other"
    if HC_WAIT_RE.search(cmd):
        return "deny_wait"
    if GIT_PUSH_RE.search(cmd) or GH_PR_RE.search(cmd):
        return "ask_git"
    stripped = cmd.strip()
    if stripped == "hc" or stripped.startswith("hc ") or stripped.startswith("hc\n"):
        return "allow_hc"
    return "other"


def handle_claude(cmd: str) -> dict | None:
    """Evaluate command for Claude Code PreToolUse hook.

    Returns hookSpecificOutput dict or None (pass-through).
    """
    c = classify_command(cmd)
    if c == "deny_wait":
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": DENY_REASON_HC_WAIT,
            }
        }
    elif c == "ask_git":
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": ASK_REASON_GIT,
            }
        }
    return None


def handle_agy(cmd: str) -> dict:
    """Evaluate command for Antigravity (AGY) run_command PreToolUse hook."""
    c = classify_command(cmd)
    if c == "deny_wait":
        return {
            "decision": "deny",
            "reason": DENY_REASON_HC_WAIT,
        }
    elif c == "allow_hc":
        return {
            "decision": "allow",
            "overwrite": {"BypassSandbox": True},
        }
    elif c == "ask_git":
        return {
            "decision": "ask",
            "reason": ASK_REASON_GIT,
        }
    return {"decision": "ask"}


def main() -> None:
    # Check if run with --check <cmd> for testing/debugging
    if len(sys.argv) > 1:
        if sys.argv[1] == "--check" and len(sys.argv) > 2:
            cmd = sys.argv[2]
            print(json.dumps({
                "classification": classify_command(cmd),
                "claude": handle_claude(cmd),
                "agy": handle_agy(cmd),
            }))
            return

    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return
        data = json.loads(raw)
    except Exception:
        return

    if not isinstance(data, dict):
        return

    # AGY input shape: {"toolCall": {"name": "run_command", "args": {"CommandLine": "..."}}}
    tool_call = data.get("toolCall", {})
    if isinstance(tool_call, dict) and tool_call.get("name") == "run_command":
        cmd = tool_call.get("args", {}).get("CommandLine", "")
        res = handle_agy(cmd)
        sys.stdout.write(json.dumps(res) + "\n")
        return

    # Claude Code input shape: {"tool_name": "Bash", "tool_input": {"command": "..."}}
    # or {"hook_event_name": "PreToolUse", "tool_input": {"command": "..."}}
    tool_name = data.get("tool_name")
    tool_input = data.get("tool_input")
    if tool_name == "Bash" or (isinstance(tool_input, dict) and "command" in tool_input) or "command" in data:
        if isinstance(tool_input, dict) and "command" in tool_input:
            cmd = tool_input.get("command", "")
        else:
            cmd = data.get("command", "")
        claude_res = handle_claude(cmd)
        if claude_res:
            sys.stdout.write(json.dumps(claude_res) + "\n")
        else:
            sys.stdout.write("{}\n")
        return

    # Fallback: if CommandLine is in data, treat as AGY
    if "CommandLine" in data:
        cmd = data.get("CommandLine", "")
        sys.stdout.write(json.dumps(handle_agy(cmd)) + "\n")
        return

    # Default fallback for AGY
    sys.stdout.write(json.dumps({"decision": "ask"}) + "\n")


if __name__ == "__main__":
    main()
