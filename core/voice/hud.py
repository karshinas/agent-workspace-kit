#!/usr/bin/env python3
"""Two-line status HUD for Claude Code and agy. Reads status-line JSON on stdin."""
import argparse, json, os, subprocess, sys
from pathlib import Path

R, G, A, X = "\033[31m", "\033[32m", "\033[33m", "\033[0m"


def clamp(v):
    try:
        return None if v is None or isinstance(v, bool) else max(0, min(100, round(float(v))))
    except (TypeError, ValueError, OverflowError):
        return None


def bar(pct):
    if pct is None:
        return "▱" * 10 + " --"
    col = G if pct < 60 else A if pct < 85 else R
    n = round(pct / 10)
    return f"{col}{'▰' * n}{'▱' * (10 - n)}{X} {pct}%"


def used_from_remaining(q):
    try:
        return 100 - float(q["remaining_fraction"]) * 100
    except (TypeError, KeyError, ValueError):
        return None


def adapt(engine, d):
    g = lambda o, *k: _get(o, k)
    if engine == "agy":
        q = d.get("quota") or {}
        # shortcut: agy has several quota buckets; show gemini-*, the one the default model uses
        five, wk = used_from_remaining(q.get("gemini-5h")), used_from_remaining(q.get("gemini-weekly"))
    else:
        five = g(d, "rate_limits", "five_hour", "used_percentage")
        wk = g(d, "rate_limits", "seven_day", "used_percentage")
    return {
        "model": g(d, "model", "display_name"),
        "cwd": d.get("cwd") or g(d, "workspace", "current_dir"),
        "ctx": clamp(g(d, "context_window", "used_percentage")),
        "five_h": clamp(five),
        "week": clamp(wk),
    }


def _get(o, keys):
    for k in keys:
        o = o.get(k) if isinstance(o, dict) else None
    return o


def git_branch(cwd):
    try:
        return subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
                              capture_output=True, text=True, timeout=0.5).stdout.strip() or None
    except Exception:
        return None


def badge():
    flag = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / ".ponytail-active"
    try:
        lines = flag.read_text().splitlines()
    except OSError:
        return ""
    mode = (lines[0].strip() if lines else "")
    if mode in ("", "full"):
        return "\033[38;5;108m[PONYTAIL]\033[0m"
    return f"\033[38;5;{173 if mode == 'ultra' else 108}m[PONYTAIL:{mode.upper()}]\033[0m"


def render(engine, d):
    f = adapt(engine, d if isinstance(d, dict) else {})
    cwd = f["cwd"] or os.getcwd()
    branch = git_branch(cwd) if isinstance(cwd, str) else None
    l1 = f"{f['model'] or '--'} · {Path(cwd).name if isinstance(cwd, str) and cwd else '--'} · {branch or '--'}"
    l2 = f"CTX {bar(f['ctx'])}  5H {bar(f['five_h'])}  WK {bar(f['week'])}"
    b = badge() if engine == "claude" else ""  # ponytail flag is Claude-plugin state
    l1 = " ".join(l1.replace("\x1b", "").split())  # keep line 1 a single clean line
    return l1 + "\n" + l2 + (" " + b if b else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["claude", "agy"], default="claude")
    engine = ap.parse_args().engine
    raw = sys.stdin.read()
    try:
        d = json.loads(raw)
    except Exception:
        d = {}
    if os.environ.get("AI_VOICE_HUD_CAPTURE") == "1":
        try:
            p = Path.home() / ".ai-voice" / "cache"
            p.mkdir(parents=True, exist_ok=True)
            (p / f"last-{engine}.json").write_text(raw)
        except Exception:
            pass
    try:
        out = render(engine, d)
    except Exception:
        out = "--\n" + f"CTX {bar(None)}  5H {bar(None)}  WK {bar(None)}"
    print(out)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        print("--\nCTX --  5H --  WK --")
    sys.exit(0)
