#!/usr/bin/env python3
"""Background supervisor for one task's Tech Lead (agent or mechanical loop).

Usage:
  agentkit supervise <task> --lead <name> --pm <terminal> [--brief "<lead brief>"] [--target .] [--mode agent|script] [--interval 2] [--dry-run]
  python3 scripts/supervise_task.py <task> --lead lead-<alias> --pm <id> [--mode agent|script]

Spawns the Lead as its own child, reads the Lead's tagged `hc send` lines from stdin
(NEEDS_USER: -> forwarded to the PM, ROTATE: -> rotate when idle, no tag -> log only),
and does the mechanical lifecycle work: rotation, quota failover, crash restart.
Log: docs/task-plans/<task>/supervisor.log. Exits 0 on `Status: COMPLETE` in PROGRESS.md.
After a HARD-HALT it keeps running (log + forward only): exiting would kill the Lead tree.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import select
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from failover import execute_failover, terminal_program  # noqa: E402
from rotate_worker import clean_boundary, execute_rotate, read_terminal, resume_brief  # noqa: E402
from watch_worker import PROMPT_PATTERNS, QUOTA_PATTERNS, read_terminal_lines  # noqa: E402

KIT_ROOT = Path(__file__).resolve().parent.parent
MISSES = 3  # consecutive non-live reads before the Lead counts as dead (a single `hc get` blip must not kill it)
FINAL = ("done", "idle", "ended", "error")  # any other child state counts as busy


def status_of(data: dict | None) -> str | None:
    """`status` is an object in `hc get` and a plain string in `hc ls`."""
    s = (data or {}).get("status")
    return s.get("state") if isinstance(s, dict) else s


def template_program(role: str = "tech-lead") -> str:
    """Program basename of the role template's `command:` (user's herdr-core copy first, then the kit's)."""
    for d in (Path.home() / ".config" / "herdr-core" / "templates", KIT_ROOT / "core" / "templates"):
        f = d / f"{role}.md"
        if f.is_file():
            m = re.search(r"^command:\s*(.+)$", f.read_text(), re.M)
            if m:
                return Path(shlex.split(m.group(1))[0]).name
    return ""


class Supervisor:
    def __init__(self, a: argparse.Namespace):
        self.task, self.lead, self.pm, self.brief = a.task, a.lead, a.pm, a.brief
        self.target = Path(a.target).resolve()
        self.interval, self.dry = a.interval, a.dry_run
        self.mode = getattr(a, "mode", "script")
        self.plan = self.target / "docs" / "task-plans" / self.task
        self.me = "sup-" + self.lead.removeprefix("lead-")
        self.rotate_pending = False
        self.halted = False
        self.restarts = 0
        self.misses = 0
        self.engine = ""  # program the Lead last ran on, so a restart keeps a failed-over Lead on its engine
        self.complete_logged = False
        self.prev_status: str | None = None

    # ---- output ----
    def log(self, kind: str, text: str = "") -> None:
        line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} {kind} {text}".rstrip()
        if self.dry:
            print(f"[dry-run] log: {line}")
            return
        try:
            self.plan.mkdir(parents=True, exist_ok=True)
            with open(self.plan / "supervisor.log", "a") as f:
                f.write(line + "\n")
        except OSError as e:  # never die over the log: exiting would kill the Lead tree
            print(f"supervisor.log unwritable ({e}): {line}", file=sys.stderr)

    def send(self, dest: str, text: str) -> None:
        if self.dry:
            print(f"[dry-run] would run: hc send {dest} {text!r}")
            return
        with contextlib.suppress(OSError):
            subprocess.run(["hc", "send", dest, text], capture_output=True, check=False)

    def needs_user(self, text: str) -> None:
        self.send(self.pm, f"{self.me}: NEEDS_USER: {text}")

    def hard_halt(self, reason: str) -> None:
        self.log("HARD-HALT", reason)
        self.send(self.pm, f"{self.me}: HARD-HALT: {reason}")
        self.halted = True

    def call(self, fn, *args, **kw) -> tuple[int, list[str]]:
        """Run execute_rotate/execute_failover; return (rc, captured output lines)."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fn(*args, dry_run=self.dry, **kw)
        if self.dry:
            print(buf.getvalue(), end="")
        return rc, [l.strip() for l in buf.getvalue().splitlines() if l.strip()]

    # ---- Lead lifecycle ----
    def brief_for(self, info: dict | None) -> str:
        return resume_brief(self.task, (info or {}).get("parent") or os.environ.get("HC_TERMINAL_ID"))

    def respawn(self, info: dict | None, restart: bool = False) -> tuple[int, list[str]]:
        """Rotate (restart=False) or cold-resume (restart=True) the Lead. A Lead running on another engine than the
        template's is respawned through failover with to_engine=that engine, so it stays on the engine that works."""
        prog = terminal_program(info) if info else self.engine
        if prog and prog != template_program():
            roles = self.target / ".agents" / "roles.json"
            roles = roles if roles.exists() else KIT_ROOT / "core" / "config" / "roles.json"
            try:
                engines = json.loads(roles.read_text()).get("engines", {})
            except (OSError, ValueError):
                engines = {}
            eng = next((n for n, c in engines.items() if Path(c.get("bin", n)).name == prog), None)
            if eng:
                ok, why = (True, "") if restart else clean_boundary(self.target, self.task)  # failover has no git check
                if not ok:
                    return 1, [why]
                rc, lines = self.call(execute_failover, self.lead, self.target, explicit_role="tech-lead", to_engine=eng,
                                      task_brief=self.brief_for(info), explicit_task=self.task)
                if rc == 0:
                    return rc, lines
                if not restart and read_terminal(self.lead) is None:
                    return 2, lines  # failover killed the Lead, then its own spawn failed: not a refusal
                if rc != 1:
                    return rc, lines
                self.log("ROTATE-ENGINE-FALLBACK", f"{eng} not usable for {self.lead}: {' | '.join(lines)}")
        return self.call(execute_rotate, self.lead, self.target, explicit_task=self.task, explicit_role="tech-lead",
                         force=restart, alert_to=self.pm)

    def spawn_lead(self) -> None:
        if self.brief:
            cmd = ["hc", "run", "--bg", "--name", self.lead, "--cwd", str(self.target), "--label", f"task={self.task}",
                   "--label", "role=tech-lead", "tech-lead", self.brief]
            if self.dry:
                print(f"[dry-run] would run: {shlex.join(cmd[:-1])} <brief>")
                return
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, check=False)
                rc, why = res.returncode, res.stderr.strip()
            except OSError as e:
                rc, why = 127, str(e)
        else:
            rc, lines = self.respawn(None, restart=True)
            why = " | ".join(lines)
        if rc != 0:
            self.hard_halt(f"could not spawn {self.lead}: {why}")
        else:
            self.log("SPAWNED", self.lead)

    def working_children(self, address: str | None) -> bool | None:
        """True/False, or None when the answer is unknown (no address, or `hc ls` unreadable): then do nothing this tick."""
        if not address:
            return None
        try:
            res = subprocess.run(["hc", "ls", "--json"], capture_output=True, text=True, check=False, timeout=15)
            rows = json.loads(res.stdout)["terminals"] if res.returncode == 0 else None
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
            return None
        if not isinstance(rows, list):
            return None
        return any(r.get("parent") == address and status_of(r) not in FINAL for r in rows if isinstance(r, dict))

    # ---- messages (D-1) ----
    # shortcut: a tty line holds 4 KB, so a longer report is cut; reports must point to a file (D-1)
    def feed(self, line: str) -> None:
        """One non-empty line is one complete message (D-1)."""
        s = line.strip()
        if not s:
            return
        kind, text = next(((t, s[len(t) + 1:].strip()) for t in ("NEEDS_USER", "ROTATE") if s.startswith(t + ":")), ("ROUTINE", s))
        self.log(kind, text)
        if kind == "NEEDS_USER":
            self.needs_user(text)
        elif kind == "ROTATE" and not self.halted:
            self.rotate_pending = True

    # ---- one tick (D-4) ----
    def complete(self) -> bool:
        try:
            return "Status: COMPLETE" in (self.plan / "PROGRESS.md").read_text(errors="replace")
        except OSError:
            return False

    def tick(self) -> bool:
        """Return True when the supervisor should exit 0."""
        if self.complete():
            if not self.complete_logged:
                self.complete_logged = True
                self.log("COMPLETE", self.task)
            info = read_terminal(self.lead)  # the Lead writes COMPLETE before its final report: let it finish
            live = info is not None and info.get("state") == "live"
            self.misses = 0 if live else self.misses + 1
            if (live and status_of(info) != "working") or self.misses >= MISSES:  # a single failed read is not "gone"
                self.send(self.pm, f"sup: {self.task} COMPLETE, supervisor exiting")
                return True
            return False
        if self.halted:
            return False

        info = read_terminal(self.lead)
        if info is None or info.get("state") != "live":
            if self.dry:  # nothing was really spawned, so this is not a death
                print(f"[dry-run] {self.lead} is not live yet; the real run would see it after the spawn")
                return False
            self.misses += 1
            if self.misses < MISSES:
                return False
            self.misses, self.restarts = 0, self.restarts + 1
            self.rotate_pending, self.prev_status = False, None
            if self.restarts > 1:
                self.hard_halt(f"{self.lead} died again after a restart")
                return False
            self.log("RESTART", f"{self.lead} gone without COMPLETE")
            rc, lines = self.respawn(None, restart=True)
            if rc != 0:
                self.hard_halt(f"restart of {self.lead} failed: {' | '.join(lines)}")
            return False
        self.misses = 0
        self.engine = terminal_program(info)

        status = status_of(info)
        if self.rotate_pending and status != "working" and self.working_children(info.get("address")) is False:
            rc, lines = self.respawn(info)
            self.rotate_pending, self.prev_status = False, None
            why = " | ".join(lines)
            if rc == 0:
                self.restarts = 0  # a healthy rotation: a later death gets a fresh restart
                self.log("ROTATED", self.lead)
            elif rc == 1:
                self.log("ROTATE-REFUSED", why)
                first = next((l for l in lines if l.startswith(("⚠️", "❌", "Error"))), lines[-1] if lines else "")
                self.send(self.lead, f"SUPERVISOR: rotation refused: {first}")
            else:
                self.hard_halt(f"rotation of {self.lead} failed: {why}")
            return False

        if self.prev_status == "working" and status != "working":
            screen = read_terminal_lines(self.lead, 8)  # bottom banners only; the Lead's own text mentions quotas
            quota = any(p.search(l) for l in screen for p in QUOTA_PATTERNS)
            prompt = next((l for l in screen for p in PROMPT_PATTERNS if p.search(l)), None)
            if quota:
                rc, lines = self.call(execute_failover, self.lead, self.target, explicit_role="tech-lead",
                                      task_brief=self.brief_for(info), explicit_task=self.task)
                if rc == 0:
                    self.log("FAILOVER", self.lead)
                elif rc == 2:
                    self.log("QUOTA_EXHAUSTED", self.lead)
                    self.needs_user(f"QUOTA_EXHAUSTED for {self.lead}")
                    self.halted = True
                else:
                    self.hard_halt(f"failover of {self.lead} failed: {' | '.join(lines)}")
                status = None
            elif prompt:
                self.log("PROMPT", prompt)
                self.needs_user(f"{self.lead} waiting at prompt: {prompt}")
        self.prev_status = status
        return False

    # ---- loop ----
    def run(self) -> int:
        try:
            fd = sys.stdin.fileno()
        except (AttributeError, ValueError, OSError):
            fd = None
        buf = b""
        # shortcut: test hook (SUPERVISE_MAX_TICKS) so the loop ends in tests; unset in production
        max_ticks = int(os.environ.get("SUPERVISE_MAX_TICKS", "0"))
        ticks, last_tick = 0, 0.0
        while True:
            try:  # any failure is logged and the loop goes on: exiting would kill the Lead tree
                ready = select.select([fd] if fd is not None else [], [], [], min(self.interval, 0.25))[0]
                now = time.monotonic()
                if ready:
                    data = os.read(fd, 4096)
                    if not data:  # EOF: stop reading stdin, keep ticking
                        fd = None
                        data = b"\n" if buf else b""
                    buf += data
                    *lines, buf = buf.split(b"\n")
                    for l in lines:
                        self.feed(l.decode(errors="replace"))
                if now - last_tick >= self.interval:
                    last_tick, ticks = now, ticks + 1
                    if (max_ticks and ticks > max_ticks) or self.tick():
                        return 0
            except Exception as e:  # noqa: BLE001
                with contextlib.suppress(Exception):
                    self.log("ERROR", repr(e))

    def dry_pass(self) -> int:
        if select.select([sys.stdin], [], [], 0.2)[0]:
            for l in os.read(sys.stdin.fileno(), 65536).decode(errors="replace").splitlines():
                self.feed(l)
        self.spawn_lead()
        self.tick()
        return 0


def spawn_agent_supervisor(a: argparse.Namespace) -> int:
    target = Path(a.target).resolve()
    task = a.task
    lead = a.lead
    pm = a.pm
    sup_name = "sup-" + lead.removeprefix("lead-")

    if a.dry_run:
        print(f"[dry-run] would run: hc run --bg --name {sup_name} --cwd {target} --label task={task} --label role=supervisor supervisor <brief>")
        if a.brief:
            print(f"[dry-run] would run: hc run --bg --name {lead} --cwd {target} --label task={task} --label role=tech-lead tech-lead <brief>")
        return 0

    sup_info = read_terminal(sup_name)
    if sup_info is not None and sup_info.get("state") == "live":
        print(f"Error: terminal '{sup_name}' is already live.", file=sys.stderr)
        return 1

    sup_brief = (
        f"You are the AI Supervisor for task {task} ({sup_name}). "
        f"Your Tech Lead is {lead}. Your PM is {pm}. "
        f"Target repo: {target}. "
        f"Follow core/skills/ai-agent-supervisor/SKILL.md: "
        f"actively supervise {lead}, route event messages (forward NEEDS_USER: to PM {pm}, append USER_STEERING: to clarifications.md and relay to {lead}), "
        f"enforce the 4-point pre-rotation quality gate on ROTATE:, execute stateless rotation handshakes, "
        f"and proactively unstick prompts, failovers, and stalls."
    )

    sup_cmd = [
        "hc", "run", "--bg",
        "--name", sup_name,
        "--cwd", str(target),
        "--label", f"task={task}",
        "--label", "role=supervisor",
        "supervisor",
        sup_brief,
    ]
    try:
        res = subprocess.run(sup_cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            print(f"Error: could not spawn supervisor {sup_name}: {res.stderr.strip()}", file=sys.stderr)
            return res.returncode
    except OSError as e:
        print(f"Error: failed to execute hc: {e}", file=sys.stderr)
        return 127

    plan_dir = target / "docs" / "task-plans" / task
    log_file = plan_dir / "supervisor.log"

    def write_log(kind: str, text: str = "") -> None:
        try:
            plan_dir.mkdir(parents=True, exist_ok=True)
            line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} {kind} {text}".rstrip()
            with open(log_file, "a") as f:
                f.write(line + "\n")
        except OSError as e:
            print(f"supervisor.log unwritable ({e})", file=sys.stderr)

    if a.brief:
        lead_info = read_terminal(lead)
        if lead_info is not None and lead_info.get("state") == "live":
            write_log("ATTACHED", lead)
        else:
            lead_cmd = [
                "hc", "run", "--bg",
                "--name", lead,
                "--cwd", str(target),
                "--label", f"task={task}",
                "--label", "role=tech-lead",
                "tech-lead",
                a.brief,
            ]
            try:
                res_lead = subprocess.run(lead_cmd, capture_output=True, text=True, check=False)
                if res_lead.returncode != 0:
                    print(f"Error: could not spawn lead {lead}: {res_lead.stderr.strip()}", file=sys.stderr)
                    return res_lead.returncode
                write_log("SPAWNED", lead)
            except OSError as e:
                print(f"Error: failed to execute hc for lead: {e}", file=sys.stderr)
                return 127

    write_log("SPAWNED", f"{sup_name} (mode: agent)")
    print(f"Spawned AI Supervisor {sup_name} (role: supervisor) for task {task}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Supervise one task's Tech Lead: tag relay, rotation, failover, restart.")
    p.add_argument("task")
    p.add_argument("--lead", required=True, help="Lead terminal name (e.g. lead-<alias>)")
    p.add_argument("--pm", required=True, help="terminal that receives NEEDS_USER and HARD-HALT lines")
    p.add_argument("--brief", default=None, help="Lead brief; without it the Lead cold-resumes from disk")
    p.add_argument("--target", default=".", help="repo root (default: current)")
    p.add_argument("--interval", type=float, default=2.0)
    p.add_argument("--dry-run", action="store_true", help="one pass; print decisions, no run/kill/send")
    p.add_argument("--mode", choices=["agent", "script"], default="script",
                   help="supervision mode: 'agent' spawns AI CLI supervisor terminal; 'script' runs mechanical Python loop (default: script)")
    a = p.parse_args()

    if a.mode == "agent":
        return spawn_agent_supervisor(a)

    if not a.dry_run and not os.environ.get("HC_TERMINAL_ID"):
        print("Error: HC_TERMINAL_ID is unset; start the supervisor as a Herdr terminal so the Lead's reports reach it.", file=sys.stderr)
        return 1
    sup = Supervisor(a)
    info = read_terminal(a.lead)
    if info is not None and info.get("state") == "live":
        print(f"Error: terminal '{a.lead}' is already live; its reports would not reach this supervisor.", file=sys.stderr)
        return 1
    if a.dry_run:
        return sup.dry_pass()
    sup.spawn_lead()
    return sup.run()


if __name__ == "__main__":
    sys.exit(main())
