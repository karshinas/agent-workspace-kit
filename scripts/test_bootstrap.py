#!/usr/bin/env python3
"""Self-check for bootstrap.py: python3 scripts/test_bootstrap.py"""

import json
import shlex
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BOOTSTRAP = Path(__file__).resolve().parent / "bootstrap.py"
FAILOVER = Path(__file__).resolve().parent / "failover.py"


def run(target: Path, home: Path, *flags: str, input_text: str = "") -> str:
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run([sys.executable, str(BOOTSTRAP), str(target), *flags],
                          env=env, capture_output=True, text=True, input=input_text, check=True).stdout


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    home, origin, proj = tmp / "home", tmp / "origin", tmp / "proj"
    home.mkdir()
    origin.mkdir()
    git(origin, "init", "-q", "-b", "develop")
    git(origin, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
    subprocess.run(["git", "clone", "-q", str(origin), str(proj)], check=True)
    (proj / "package.json").write_text(json.dumps({"scripts": {"lint": "x", "test": "x"}, "dependencies": {"next": "1"}}))
    (proj / "pnpm-lock.yaml").write_text("")

    run(proj, home)
    agents_md = (proj / "AGENTS.md").read_text()
    assert "`develop`" in agents_md, "base branch from origin/HEAD"
    assert "pnpm lint && pnpm test" in agents_md, "check commands from package.json"
    assert "OUR MOTTO & MINDSET" in agents_md, "motto and mindset present in AGENTS.md"
    assert "Active Supervision, Never Fire-and-Forget" in agents_md, "active supervision principle present"
    assert "{{" not in agents_md, "placeholders filled"
    claude_copy = proj / ".claude" / "skills" / "interview-me"
    assert claude_copy.is_dir() and not claude_copy.is_symlink() and (claude_copy / "SKILL.md").exists(), "real copies for Claude"
    assert sorted(x.name for x in (proj / ".claude" / "skills").iterdir()) == sorted(x.name for x in (proj / ".agents" / "skills").iterdir())
    assert not list(proj.rglob("__pycache__")), "no pycache copied"
    assert (home / ".config" / "herdr-core" / "templates" / "pm.md").exists(), "herdr templates"
    assert (home / ".config" / "herdr-core" / "templates" / "interviewer.md").exists(), "interviewer template"
    pm_template = (home / ".config" / "herdr-core" / "templates" / "pm.md").read_text()
    assert "command: " in pm_template and not pm_template.startswith("command: None"), "herdr template command dynamically resolved"
    interviewer_template = (home / ".config" / "herdr-core" / "templates" / "interviewer.md").read_text()
    assert "command: " in interviewer_template and not interviewer_template.startswith("command: None"), "interviewer template command dynamically resolved"
    assert all((proj / "docs" / f"codebase-map.{e}").exists() for e in ("json", "md", "html")), "map written"
    assert "codebase-map" in (proj / ".git" / "hooks" / "pre-commit").read_text(), "refresh hook installed"
    assert ">>> check-commands >>>" not in (proj / ".git" / "hooks" / "pre-commit").read_text(), "check hook is opt-in"

    # Test opt-in pre-commit checks flag
    run(proj, home, "--update", "--install-pre-commit-checks")
    assert ">>> check-commands >>>" in (proj / ".git" / "hooks" / "pre-commit").read_text(), "opt-in pre-commit checks installed"
    assert "pnpm lint && pnpm test" in (proj / ".git" / "hooks" / "pre-commit").read_text()
    assert "| `./` | frontend | nextjs |" in agents_md, "Ownership from the map"
    assert (proj / ".agents" / "skills" / "verify-ui").exists(), "UI skills kept when there is a frontend"
    assert (proj / ".agents" / "hooks.json").exists(), "hooks.json installed"
    assert (proj / ".agents" / "scripts" / "herdr_hook.py").is_file() and os.access(proj / ".agents" / "scripts" / "herdr_hook.py", os.X_OK), "herdr_hook executable"
    claude_settings = json.loads((proj / ".claude" / "settings.json").read_text())
    assert "Bash(hc *)" in claude_settings["permissions"]["allow"], "claude settings allow hc"
    assert "Bash(hc wait*)" in claude_settings["permissions"]["deny"], "claude settings deny hc wait"
    assert "Task(*)" in claude_settings["permissions"]["deny"], "claude settings deny Task subagents"
    assert "Agent(*)" in claude_settings["permissions"]["deny"], "claude settings deny Agent subagents"
    assert "Bash(git push*)" in claude_settings["permissions"]["ask"], "claude settings ask git push"
    assert "Bash(gh pr create*)" in claude_settings["permissions"]["ask"], "claude settings ask gh pr create"
    assert "Bash(gh pr merge*)" in claude_settings["permissions"]["ask"], "claude settings ask gh pr merge"
    assert any(
        any(h.get("command") == 'python3 "$CLAUDE_PROJECT_DIR"/.agents/scripts/herdr_hook.py' for h in e.get("hooks", []))
        for e in claude_settings.get("hooks", {}).get("PreToolUse", [])
    ), "claude settings PreToolUse hook installed"

    # Test settings merge preserves existing entries
    dummy_claude = tmp / "dummy_claude"
    dummy_claude.mkdir()
    (dummy_claude / "settings.json").write_text(json.dumps({
        "permissions": {
            "allow": ["Bash(custom_allow)"],
            "deny": ["Bash(custom_deny)"],
            "ask": ["Bash(custom_ask)"]
        }
    }))
    sys.path.insert(0, str(BOOTSTRAP.parent))
    from bootstrap import configure_claude_permissions
    configure_claude_permissions(dummy_claude)
    merged_settings = json.loads((dummy_claude / "settings.json").read_text())
    assert "Bash(custom_allow)" in merged_settings["permissions"]["allow"]
    assert "Bash(hc *)" in merged_settings["permissions"]["allow"]
    assert "Bash(custom_deny)" in merged_settings["permissions"]["deny"]
    assert "Bash(hc wait*)" in merged_settings["permissions"]["deny"]
    assert "Bash(custom_ask)" in merged_settings["permissions"]["ask"]
    assert "Bash(git push*)" in merged_settings["permissions"]["ask"]

    # T-07b: dedupe herdr hooks, keep foreign hooks, quote $CLAUDE_PROJECT_DIR
    dedupe_dir = tmp / "dedupe_claude"
    dedupe_dir.mkdir()
    foreign = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo foreign"}]}
    (dedupe_dir / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 .agents/scripts/herdr_hook.py"}]},
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 /abs/.agents/scripts/herdr_hook.py"}]},
        foreign]}}))
    for _ in range(2):  # rerun stays at one entry
        configure_claude_permissions(dedupe_dir)
    pre = json.loads((dedupe_dir / "settings.json").read_text())["hooks"]["PreToolUse"]
    herdr_cmds = [h["command"] for e in pre for h in e["hooks"] if "herdr_hook.py" in h["command"]]
    assert herdr_cmds == ['python3 "$CLAUDE_PROJECT_DIR"/.agents/scripts/herdr_hook.py'], herdr_cmds
    assert foreign in pre, "foreign hook survives dedupe"

    # Non-dict item in an entry's hooks list must not crash the dedupe
    (dedupe_dir / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": ["junk", {"command": "x herdr_hook.py"}]}]}}))
    configure_claude_permissions(dedupe_dir)
    assert "junk" in json.loads((dedupe_dir / "settings.json").read_text())["hooks"]["PreToolUse"][0]["hooks"]

    # AGY hooks: absolute path on fresh install; existing file rewritten surgically
    from bootstrap import install_agy_hooks
    agy_dir = tmp / "agy_hooks"
    agy_dir.mkdir()
    script = agy_dir / ".agents" / "scripts" / "herdr_hook.py"
    core_hooks = BOOTSTRAP.parent.parent / "core" / "config" / "hooks.json"
    fresh = agy_dir / "fresh.json"
    install_agy_hooks(fresh, core_hooks, script)
    assert f"python3 {shlex.quote(str(script.resolve()))}" in fresh.read_text(), "fresh AGY hook is absolute"
    old = agy_dir / "old.json"
    old.write_text(json.dumps({"a": {"PreToolUse": [{"hooks": [{"command": "python3 scripts/herdr_hook.py"}, {"command": "echo mine"}]}]}}))
    install_agy_hooks(old, core_hooks, script)
    cmds = [h["command"] for h in json.loads(old.read_text())["a"]["PreToolUse"][0]["hooks"]]
    assert cmds == [f"python3 {shlex.quote(str(script.resolve()))}", "echo mine"], cmds

    # T-09: effort_flag template vs plain flag
    from failover import build_command
    from bootstrap import template_command
    eng = json.loads((BOOTSTRAP.parent.parent / "core" / "config" / "roles.json").read_text())
    codex = build_command("codex", "tera", "high", eng["engines"])
    assert "-c" in codex and "model_reasoning_effort=high" in codex and "--reasoning-effort" not in codex, codex
    assert build_command("claude", "opus", "high", eng["engines"])[-2:] == ["--effort", "high"]
    one_role = {"engines": eng["engines"], "roles": {"r": {"effort": "high", "chain": [{"engine": "codex", "model": "tera"}]}}}
    assert "model_reasoning_effort=high" in template_command("r", one_role, {"codex"})
    one_role["roles"]["r"]["chain"][0] = {"engine": "claude", "model": "opus"}
    assert template_command("r", one_role, {"claude"}).endswith("--effort high")

    # Test hook script execution with Claude and AGY input shapes
    hook_script_path = proj / ".agents" / "scripts" / "herdr_hook.py"
    def run_hook(stdin_data: dict) -> dict:
        out = subprocess.run(
            [sys.executable, str(hook_script_path)],
            input=json.dumps(stdin_data),
            capture_output=True,
            text=True,
            check=True
        ).stdout.strip()
        return json.loads(out) if out else {}

    # Claude shape tests
    res = run_hook({"tool_name": "Bash", "tool_input": {"command": "hc wait worker"}})
    assert res.get("hookSpecificOutput", {}).get("permissionDecision") == "deny", "Claude hook denies hc wait"

    res = run_hook({"tool_name": "Agent", "tool_input": {"prompt": "subtask"}})
    assert res.get("hookSpecificOutput", {}).get("permissionDecision") == "deny", "Claude hook denies Agent subagent"

    res = run_hook({"tool_name": "Task", "tool_input": {"prompt": "subtask"}})
    assert res.get("hookSpecificOutput", {}).get("permissionDecision") == "deny", "Claude hook denies Task subagent"

    res = run_hook({"tool_name": "Bash", "tool_input": {"command": "git -C . push origin master"}})
    assert res.get("hookSpecificOutput", {}).get("permissionDecision") == "ask", "Claude hook asks git -C . push"

    res = run_hook({"tool_name": "Bash", "tool_input": {"command": "git push"}})
    assert res.get("hookSpecificOutput", {}).get("permissionDecision") == "ask", "Claude hook asks git push"

    res = run_hook({"tool_name": "Bash", "tool_input": {"command": "gh pr create --title foo"}})
    assert res.get("hookSpecificOutput", {}).get("permissionDecision") == "ask", "Claude hook asks gh pr create"

    res = run_hook({"tool_name": "Bash", "tool_input": {"command": "hc run dev 'echo 1'"}})
    assert res == {}, "Claude hook passes hc run"

    res = run_hook({"tool_name": "Bash", "tool_input": {"command": "git status"}})
    assert res == {}, "Claude hook passes git status"

    # AGY shape tests
    res = run_hook({"toolCall": {"name": "invoke_subagent", "args": {"Prompt": "do work"}}})
    assert res.get("decision") == "deny", "AGY hook denies invoke_subagent"

    res = run_hook({"toolCall": {"name": "run_command", "args": {"CommandLine": "hc wait worker"}}})
    assert res.get("decision") == "deny", "AGY hook denies hc wait"

    res = run_hook({"toolCall": {"name": "run_command", "args": {"CommandLine": "hc run dev 'echo 1'"}}})
    assert res.get("decision") == "allow" and res.get("overwrite", {}).get("BypassSandbox") is True, "AGY hook allows hc with bypass"

    res = run_hook({"toolCall": {"name": "run_command", "args": {"CommandLine": "git push origin master"}}})
    assert res.get("decision") == "ask", "AGY hook asks on git push"

    res = run_hook({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}})
    assert res.get("decision") == "ask", "AGY hook asks on general commands"

    # Test opt-in pre-commit checks hook (--pre-commit-checks) (T-08)
    (proj / "AGENTS.md").write_text("| Fact | Value |\n|---|---|\n| Check commands (must pass before any commit) | `python3 -c 'import sys; sys.exit(1)'` |\n")
    run(proj, home, "--pre-commit-checks")
    hook_content = (proj / ".git" / "hooks" / "pre-commit").read_text()
    assert ">>> check-commands >>>" in hook_content, "pre-commit check hook installed"

    (proj / "test_file.txt").write_text("hello")
    git(proj, "add", "test_file.txt")
    commit_res = subprocess.run(["git", "-C", str(proj), "commit", "-m", "should fail check"],
                                capture_output=True, text=True)
    assert commit_res.returncode != 0, "failing check blocks git commit"
    assert "Pre-commit check commands failed" in commit_res.stderr

    (proj / "AGENTS.md").write_text("| Fact | Value |\n|---|---|\n| Check commands (must pass before any commit) | `python3 -c 'import sys; sys.exit(0)'` |\n")
    run(proj, home, "--pre-commit-checks")
    commit_res = subprocess.run(["git", "-C", str(proj), "commit", "-m", "should pass check"],
                                capture_output=True, text=True)
    assert commit_res.returncode == 0, "passing check allows git commit"

    # Test Custom Role-by-Role (--configure with option 6)
    configure_input = "6\n3\n1\n" + "\n" * 20
    configured_out = run(proj, home, "--configure", input_text=configure_input)
    configured_roles = json.loads((proj / ".agents" / "roles.json").read_text())
    assert configured_roles["roles"]["pm"]["chain"][0] == {
        "engine": "codex", "model": "tera"
    }, "--configure promotes selected engine and model for a role"
    assert any(c["engine"] == "claude" for c in configured_roles["roles"]["pm"]["chain"][1:]), "--configure preserves failover chain"
    assert "Engine [1]:" in configured_out and "Model [" in configured_out, "--configure prompts for engine and model"

    # Test All AGY preset (--preset all-agy) with gemini-3.8-flash across roles
    run(proj, home, "--preset", "all-agy")
    agy_roles = json.loads((proj / ".agents" / "roles.json").read_text())
    for role_name, rcfg in agy_roles["roles"].items():
        assert rcfg["chain"][0]["engine"] == "agy", f"{role_name} primary is agy"
        assert rcfg["chain"][0]["model"] == "gemini-3.8-flash", f"{role_name} model is gemini-3.8-flash"
        engines_in_chain = [c["engine"] for c in rcfg["chain"]]
        assert "claude" in engines_in_chain and "codex" in engines_in_chain, f"{role_name} has full fallback chain"

    # Test Two-Engine Mix preset (claude-agy)
    run(proj, home, "--preset", "claude-agy")
    mix_roles = json.loads((proj / ".agents" / "roles.json").read_text())
    assert mix_roles["roles"]["developer"]["chain"][0]["engine"] == "claude"
    assert mix_roles["roles"]["developer"]["chain"][1]["engine"] == "agy"
    assert mix_roles["roles"]["developer"]["chain"][1]["model"] == "gemini-3.8-flash"
    assert mix_roles["roles"]["developer"]["chain"][2]["engine"] == "codex"

    # Test Failover script dry run
    failover_out = subprocess.run([
        sys.executable, str(FAILOVER), "dev-T01", "--target", str(proj), "--dry-run"
    ], capture_output=True, text=True, check=True).stdout
    assert "Worker 'dev-T01' (Role: developer)" in failover_out
    assert "Fallback engine: agy (model: gemini-3.8-flash)" in failover_out

    # Test Watch subcommand via bootstrap.py
    watch_out = subprocess.run([
        sys.executable, str(BOOTSTRAP), "watch", "dev-T01", "--dry-run"
    ], capture_output=True, text=True, check=True).stdout
    assert "Starting active supervision of worker 'dev-T01'" in watch_out
    assert "[DRY-RUN] Worker inspection verified successfully" in watch_out

    # Test Rotate subcommand via bootstrap.py
    rotate_out = subprocess.run([
        sys.executable, str(BOOTSTRAP), "rotate", "tech-lead", "--target", str(proj), "--dry-run", "--force"
    ], capture_output=True, text=True, check=True).stdout
    assert "Initiating context rotation for worker 'tech-lead' (Role: tech-lead)" in rotate_out
    assert "[DRY-RUN] Context rotation simulation" in rotate_out
    assert "Hard-Halt Fail-Safe       : Armed" in rotate_out

    # Rotate with a fake `hc` first on PATH (logs argv, serves canned `get --json`); the real hc is never called
    ROTATE = Path(__file__).resolve().parent / "rotate_worker.py"
    fake = tmp / "fakehc"
    fake.mkdir()
    (fake / "hc").write_text(
        "#!/usr/bin/env python3\n"
        "import os, sys\n"
        "d = os.environ['FAKE_HC_DIR']\n"
        "open(d + '/log', 'a').write('\\t'.join(sys.argv[1:]) + '\\n')\n"
        "if sys.argv[1] == 'get':\n"
        "    if not os.path.exists(d + '/get.json'): sys.exit(1)\n"
        "    sys.stdout.write(open(d + '/get.json').read())\n"
        "if sys.argv[1] == 'run' and os.path.exists(d + '/run_fails'): sys.exit(1)\n"
    )
    (fake / "hc").chmod(0o755)

    def rotate(repo: Path, *args: str, old=None, run_fails=False, hc_id=None):
        """Run rotate_worker.py for 'lead-tk'; return (returncode, hc log lines, stdout, stderr)."""
        state = tmp / "fakestate"
        shutil.rmtree(state, ignore_errors=True)
        state.mkdir()
        if old is not None:
            (state / "get.json").write_text(json.dumps(old))
        if run_fails:
            (state / "run_fails").write_text("")
        env = {**os.environ, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}", "FAKE_HC_DIR": str(state)}
        env.pop("HC_TERMINAL_ID", None)
        if hc_id:
            env["HC_TERMINAL_ID"] = hc_id
        res = subprocess.run([sys.executable, str(ROTATE), "lead-tk", "--task", "tk", "--target", str(repo), *args],
                             env=env, capture_output=True, text=True)
        log = state / "log"
        return res.returncode, [l.split("\t") for l in log.read_text().splitlines()] if log.exists() else [], res.stdout, res.stderr

    rrepo = tmp / "rrepo"
    (rrepo / "docs" / "task-plans" / "tk").mkdir(parents=True)
    (rrepo / "docs" / "task-plans" / "tk" / "PROGRESS.md").write_text("Gate: AWAITING GO\n")
    git(rrepo, "init", "-q")
    git(rrepo, "-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    git(rrepo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    canned = {"cwd": "/old/cwd", "parent": "t142",
              "labels": {"task": "tk", "role": "tech-lead", "herdr.seen": "1", "where": "x"}}

    # 1. parent, cwd and task/role labels carried from `hc get`; herdr.* / where dropped
    code, log, out, _ = rotate(rrepo, old=canned)
    assert code == 0, out
    run_argv = next(l for l in log if l[0] == "run")
    assert run_argv[:5] == ["run", "--bg", "--name", "lead-tk", "--parent"] and run_argv[5] == "t142", run_argv
    assert ["--cwd", "/old/cwd"] == run_argv[6:8] and "task=tk" in run_argv and "role=tech-lead" in run_argv, run_argv
    assert not any("herdr" in a or "where" in a for a in run_argv), run_argv
    assert log.index(next(l for l in log if l[0] == "get")) < log.index(next(l for l in log if l[0] == "kill")), "get before kill"
    assert "Report to your parent terminal t142" in run_argv[-1] and "Gate line in PROGRESS.md" in run_argv[-1]

    # F-1/F-2/F-5: existing terminal without a parent -> --no-parent, never $HC_TERMINAL_ID; non-dict JSON -> fallback; outlive-parent kept
    code, log, _, _ = rotate(rrepo, old={**canned, "parent": None, "die_with_parent": False}, hc_id="t99")
    run_argv = next(l for l in log if l[0] == "run")
    assert "--no-parent" in run_argv and "t99" not in run_argv and "--parent" not in run_argv, run_argv
    assert "--outlive-parent" in run_argv, run_argv
    code, log, _, _ = rotate(rrepo, old=["not", "a", "dict"], hc_id="t99")
    assert code == 0 and "t99" in next(l for l in log if l[0] == "run"), log
    # F-4: explicit --role/--task win over old labels
    code, log, _, _ = rotate(rrepo, "--role", "developer", old=canned)
    assert "role=developer" in next(l for l in log if l[0] == "run")

    # 2. restart fallback: hc get fails -> parent from $HC_TERMINAL_ID, cwd=--target, labels from task/role
    code, log, out, _ = rotate(rrepo, hc_id="t99")
    run_argv = next(l for l in log if l[0] == "run")
    assert "--parent" in run_argv and run_argv[run_argv.index("--parent") + 1] == "t99", run_argv
    assert run_argv[run_argv.index("--cwd") + 1] == str(rrepo.resolve()), run_argv
    assert "task=tk" in run_argv and "role=tech-lead" in run_argv, run_argv
    code, log, _, _ = rotate(rrepo)
    run_argv = next(l for l in log if l[0] == "run")
    assert "--parent" not in run_argv and "Report to your parent" not in run_argv[-1], run_argv

    # 3. git check runs in <target>/.worktrees/<task>: dirty main + clean worktree passes, dirty worktree blocks
    git(rrepo, "worktree", "add", "-q", str(rrepo / ".worktrees" / "tk"), "-b", "feature/tk")
    (rrepo / "dirty.txt").write_text("x")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 0 and "CLEAN" in out, out
    (rrepo / ".worktrees" / "tk" / "dirty.txt").write_text("x")
    code, log, out, _ = rotate(rrepo, old=canned)
    assert code == 1 and not any(l[0] == "kill" for l in log), "dirty worktree blocks rotation"
    code, _, _, _ = rotate(rrepo, "--force", old=canned)
    assert code == 0, "--force bypasses the check"

    # 4. Hard-Halt: failed spawn alerts --alert-to, else the old parent, else stderr only; never literal 'pm'
    code, log, _, _ = rotate(rrepo, "--force", "--alert-to", "t7", old=canned, run_fails=True)
    sends = [l for l in log if l[0] == "send"]
    assert code == 2 and len(sends) == 1 and sends[0][1] == "t7" and "HARD-HALT" in sends[0][2], log
    code, log, _, _ = rotate(rrepo, "--force", old=canned, run_fails=True)
    assert [l[1] for l in log if l[0] == "send"] == ["t142"], log
    code, log, _, err = rotate(rrepo, "--force", run_fails=True)
    assert code == 2 and not any(l[0] == "send" for l in log) and "HARD-HALT" in err, (log, err)

    # 5. dry-run prints the full respawn argv and kills/spawns nothing
    code, log, out, _ = rotate(rrepo, "--force", "--dry-run", old=canned)
    assert code == 0 and "--parent t142 --cwd /old/cwd --label task=tk --label role=tech-lead" in out, out
    assert [l[0] for l in log] == ["get"], log

    # Failover with fake hc and fake engine binaries (absolute path expected in `hc run`)
    FAILOVER_PY = Path(__file__).resolve().parent / "failover.py"
    engbin = tmp / "engbin"
    engbin.mkdir()
    for eng in ("claude", "agy", "codex"):
        (engbin / eng).write_text("#!/bin/sh\n")
        (engbin / eng).chmod(0o755)
    fo_home = tmp / "fohome"
    (fo_home / ".config" / "herdr-core" / "templates").mkdir(parents=True)
    (fo_home / ".config" / "herdr-core" / "templates" / "developer.md").write_text("---\nname: developer\n---\nTMPL-BODY-XYZ\n")

    def failover(*args: str, old=None, home=fo_home, hc_id=None, base_path=None):
        state = tmp / "fakestate"
        shutil.rmtree(state, ignore_errors=True)
        state.mkdir()
        if old is not None:
            (state / "get.json").write_text(json.dumps(old))
        env = {**os.environ, "PATH": f"{fake}{os.pathsep}{engbin}{os.pathsep}{base_path or os.environ['PATH']}",
               "FAKE_HC_DIR": str(state), "HOME": str(home)}
        env.pop("HC_TERMINAL_ID", None)
        if hc_id:
            env["HC_TERMINAL_ID"] = hc_id
        res = subprocess.run([sys.executable, str(FAILOVER_PY), "dev-T01", "--target", str(proj), *args],
                             env=env, capture_output=True, text=True)
        log = state / "log"
        return res.returncode, [l.split("\t") for l in log.read_text().splitlines()] if log.exists() else [], res.stdout

    fo_old = {"cwd": "/old/cwd", "parent": "t142", "argv": ["sh", "-c", "claude --dangerously-skip-permissions"],
              "labels": {"task": "tk", "role": "developer", "herdr.seen": "1", "where": "x"}}
    # 1. engine from argv -> next chain entry (agy); 2. parent/cwd/labels carried; absolute binary; 3. template body in brief
    code, log, out = failover(old=fo_old)
    run_argv = next(l for l in log if l[0] == "run")
    assert code == 0 and "Current engine : claude" in out, out
    assert run_argv[4:6] == ["--parent", "t142"] and run_argv[run_argv.index("--cwd") + 1] == "/old/cwd", run_argv
    assert "task=tk" in run_argv and "role=developer" in run_argv and not any("herdr" in a or a == "where" for a in run_argv), run_argv
    assert run_argv[run_argv.index("role=developer") + 1] == str(engbin / "agy"), run_argv
    assert "TMPL-BODY-XYZ" in run_argv[-1] and "name: developer" not in run_argv[-1], run_argv[-1]
    assert log.index(next(l for l in log if l[0] == "get")) < log.index(next(l for l in log if l[0] == "kill"))
    # second failover moves on: agy -> codex
    code, log, out = failover(old={**fo_old, "argv": [str(engbin / "agy"), "--yolo"], "parent": None})
    run_argv = next(l for l in log if l[0] == "run")
    assert "Current engine : agy" in out and run_argv[run_argv.index("role=developer") + 1] == str(engbin / "codex"), out
    assert "--no-parent" in run_argv and "--parent" not in run_argv, run_argv
    # 3b. no user template -> kit fallback; hc get fails -> $HC_TERMINAL_ID parent, cwd=--target, role label
    code, log, out = failover(home=tmp / "emptyhome", hc_id="t99")
    run_argv = next(l for l in log if l[0] == "run")
    assert "You are a Developer" in run_argv[-1] and run_argv[run_argv.index("--parent") + 1] == "t99", run_argv
    assert run_argv[run_argv.index("--cwd") + 1] == str(proj.resolve()) and "role=developer" in run_argv, run_argv
    # B-1: engine comes from the program, not from text in the brief or path; outlive-parent kept
    code, log, out = failover("--to", "agy", old={**fo_old, "die_with_parent": False,
                                   "argv": [str(engbin / "codex"), "-m", "x", "brief mentioning claude and .claude/skills"]})
    run_argv = next(l for l in log if l[0] == "run")
    assert "Current engine : codex" in out and str(engbin / "agy") in run_argv and "--outlive-parent" in run_argv, (out, run_argv)
    # N-3: --task wins over the old label
    code, log, out = failover("--task", "other", old=fo_old)
    assert "task=other" in next(l for l in log if l[0] == "run") and "task=tk" not in next(l for l in log if l[0] == "run")
    # N-4: engine binary missing from PATH -> error, nothing killed or spawned (agy is next after claude)
    (engbin / "agy").unlink()
    code, log, out = failover("--to", "agy", old=fo_old, base_path="/usr/bin:/bin")
    assert code == 1 and "not found on PATH" in out and not any(l[0] in ("kill", "run") for l in log), (code, out, log)
    (engbin / "agy").write_text("#!/bin/sh\n")
    (engbin / "agy").chmod(0o755)
    # 4. exhausted chain (already on the last engine) returns 2 and spawns nothing
    code, log, out = failover(old={**fo_old, "argv": [str(engbin / "codex")]})
    assert code == 2 and not any(l[0] in ("kill", "run") for l in log), (code, log)

    # Test Doctor subcommand via bootstrap.py
    doctor_out = subprocess.run([
        sys.executable, str(BOOTSTRAP), "doctor"
    ], capture_output=True, text=True, check=True).stdout
    assert "Environment Doctor" in doctor_out
    assert "Rotation Tooling (rotate) ........ Ready (rotate_worker.py)" in doctor_out

    api = tmp / "api"  # backend-only, not a git repo
    (api / "src" / "routes").mkdir(parents=True)
    (api / "package.json").write_text(json.dumps({"dependencies": {"fastify": "5"}}))
    out = run(api, home, "--skip", "jira")
    assert not (api / ".agents" / "skills" / "verify-ui").exists(), "UI skills auto-skipped without a frontend"
    assert not (api / ".agents" / "skills" / "jira-work").exists(), "--skip jira"
    assert (api / ".agents" / "skills" / "codebase-map").exists() and "no project git repo" in out

    assert (proj / ".agents" / "references" / "story-format.md").exists(), "references installed to .agents"
    assert (proj / ".claude" / "references" / "story-format.md").exists(), "references mirrored to .claude"

    skill = proj / ".agents" / "skills" / "status-update" / "SKILL.md"
    skill.write_text("local edit")
    (proj / "AGENTS.md").write_text("project-owned")
    run(proj, home)
    assert skill.read_text() == "local edit", "plain re-run keeps existing skills"
    run(proj, home, "--update")
    assert skill.read_text() != "local edit", "--update refreshes kit skills"
    assert (proj / "AGENTS.md").read_text() == "project-owned", "--update never touches project files"

    tier2 = proj / ".agents" / "skills" / "web-rules"
    tier2.mkdir()
    (tier2 / "SKILL.md").write_text("---\nname: web-rules\ndescription: Rules: bad yaml\n---\n")
    out = run(proj, home)
    assert (proj / ".claude" / "skills" / "web-rules" / "SKILL.md").exists(), "project skills mirrored to Claude"
    assert "web-rules will not load: unquoted" in out, "bad frontmatter is reported"

    (proj / ".agents" / "skills" / "plan-first-development").mkdir()
    (proj / ".agents" / "skills" / "daily-standup").mkdir()
    update_out = run(proj, home, "--update")
    assert "retired: removed 'plan-first-development'" in update_out, "retired skills cleaned on update"
    assert "retired: removed 'daily-standup'" in update_out
    assert not (proj / ".agents" / "skills" / "plan-first-development").exists()
    assert not (proj / ".agents" / "skills" / "daily-standup").exists()

sys.path.insert(0, str(BOOTSTRAP.parent))
from bootstrap import CORE_SKILLS, frontmatter_problem  # noqa: E402
bad = {p.name: frontmatter_problem(p) for p in CORE_SKILLS.iterdir() if p.is_dir() and frontmatter_problem(p)}
assert not bad, bad

print("bootstrap self-check: OK")
