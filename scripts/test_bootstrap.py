#!/usr/bin/env python3
"""Self-check for bootstrap.py: python3 scripts/test_bootstrap.py"""

import json
import shlex
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BOOTSTRAP = Path(__file__).resolve().parent / "bootstrap.py"
FAILOVER = Path(__file__).resolve().parent / "failover.py"


def run(target: Path, home: Path, *flags: str, input_text: str = "", path: str = "") -> str:
    env = {**os.environ, "HOME": str(home), **({"PATH": path} if path else {})}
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

    # Hermetic PATH: stub engine CLIs so the installed-engine set is fixed regardless of the host.
    stub_bin = tmp / "stubbin"
    stub_bin.mkdir()
    for b in ("claude", "agy", "codex"):
        (stub_bin / b).write_text("#!/bin/sh\nexit 0\n")
        (stub_bin / b).chmod(0o755)
    stub_path = f"{stub_bin}:{Path(sys.executable).parent}:/usr/bin:/bin"

    def tpl_cmd(h: Path, role: str) -> str:
        return next(l for l in (h / ".config" / "herdr-core" / "templates" / f"{role}.md").read_text().splitlines() if l.startswith("command:"))

    def want_cmd(roles: dict, role: str) -> str:
        # All stub engines are installed, so the first chain entry whose engine defines a bin wins.
        c = next(c for c in roles["roles"][role]["chain"] if roles["engines"][c["engine"]].get("bin"))
        eff, e = roles["roles"][role]["effort"], roles["engines"][c["engine"]]
        return "command: " + shlex.join([e["bin"], *e["base_flags"], e["model_flag"], c["model"],
                                         *(shlex.split(e["effort_flag"].replace("{effort}", eff)) if "{effort}" in e["effort_flag"] else (e["effort_flag"], eff)),
                                         *([e["prompt_flag"]] if e.get("prompt_flag") else [])])

    run(proj, home, path=stub_path)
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
    assert (home / ".config" / "herdr-core" / "templates" / "supervisor.md").exists(), "supervisor template"
    pm_template = (home / ".config" / "herdr-core" / "templates" / "pm.md").read_text()
    assert "command: " in pm_template and not pm_template.startswith("command: None"), "herdr template command dynamically resolved"
    interviewer_template = (home / ".config" / "herdr-core" / "templates" / "interviewer.md").read_text()
    assert "command: " in interviewer_template and not interviewer_template.startswith("command: None"), "interviewer template command dynamically resolved"
    supervisor_template = (home / ".config" / "herdr-core" / "templates" / "supervisor.md").read_text()
    assert "command: " in supervisor_template and not supervisor_template.startswith("command: None"), "supervisor template command dynamically resolved"
    fresh_roles = json.loads((BOOTSTRAP.parent.parent / "core" / "config" / "roles.json").read_text())
    for r, flags in (("ba", "--model sonnet --effort high"), ("architect", "--model opus --effort high"), ("supervisor", "--model haiku --effort low")):
        assert tpl_cmd(home, r) == f"command: claude --dangerously-skip-permissions {flags}", f"{r} template command"
        assert tpl_cmd(home, r) == want_cmd(fresh_roles, r), f"{r} template matches roles.json"
    assert all((proj / "docs" / f"codebase-map.{e}").exists() for e in ("json", "md", "html")), "map written"
    assert "codebase-map" in (proj / ".git" / "hooks" / "pre-commit").read_text(), "refresh hook installed"
    assert ">>> check-commands >>>" not in (proj / ".git" / "hooks" / "pre-commit").read_text(), "check hook is opt-in"

    # role-skills.md: generated on setup from the core roles (no project roles.json yet)
    rs = proj / "docs" / "role-skills.md"
    rows = [l for l in rs.read_text().splitlines() if l.startswith("| ") and not l.startswith(("| Role", "|---"))]
    assert len(rows) == 11, "one row per role"
    tl = next(l for l in rows if l.startswith("| tech-lead |"))
    assert tl.split("|")[4].strip() == ", ".join(f"`{n}`" for n in ("codebase-map", "context-engineering", "herdr-protocol", "migration-numbering", "multi-agent-feature-development", "planning-and-task-breakdown")), "tech-lead skills"
    assert "`tech-lead`" not in tl.split("|")[4], "role name is not a skill"
    assert "core/config/roles.json" in rs.read_text().splitlines()[0], "header names the roles source"

    # Test opt-in pre-commit checks flag
    run(proj, home, "--update", "--install-pre-commit-checks")
    assert ">>> check-commands >>>" in (proj / ".git" / "hooks" / "pre-commit").read_text(), "opt-in pre-commit checks installed"
    assert "pnpm lint && pnpm test" in (proj / ".git" / "hooks" / "pre-commit").read_text()
    assert "| `./` | frontend | nextjs |" in agents_md, "Ownership from the map"
    assert (proj / ".agents" / "skills" / "verify-ui").exists(), "UI skills kept when there is a frontend"
    assert (proj / ".agents" / "hooks.json").exists(), "hooks.json installed"
    assert (proj / ".agents" / "scripts" / "herdr_hook.py").is_file() and os.access(proj / ".agents" / "scripts" / "herdr_hook.py", os.X_OK), "herdr_hook executable"
    codex_hooks = json.loads((proj / ".codex" / "hooks.json").read_text())
    assert any("/.agents/scripts/herdr_hook.py" in h.get("command", "")
               for group in codex_hooks["hooks"]["PreToolUse"] for h in group["hooks"]), "Codex Herdr hook installed"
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

    codex_dir = tmp / "codex_hooks"
    codex_dir.mkdir()
    codex_script = codex_dir / ".agents" / "scripts" / "herdr_hook.py"
    codex_config = BOOTSTRAP.parent.parent / "core" / "config" / "codex_hooks.json"
    codex_hooks_path = codex_dir / ".codex" / "hooks.json"
    codex_hooks_path.parent.mkdir()
    foreign_codex = {"matcher": "^Bash$", "hooks": [{"type": "command", "command": "echo foreign"}]}
    codex_hooks_path.write_text(json.dumps({"hooks": {"PreToolUse": [foreign_codex]}}))
    from bootstrap import install_codex_hooks
    for _ in range(2):
        install_codex_hooks(codex_hooks_path, codex_config, codex_script)
    codex_installed = json.loads(codex_hooks_path.read_text())["hooks"]["PreToolUse"]
    assert foreign_codex in codex_installed, "Codex installer preserves foreign hooks"
    herdr_entries = [entry for entry in codex_installed if any(
        "herdr_hook.py" in hook.get("command", "") for hook in entry.get("hooks", [])
    )]
    assert len(herdr_entries) == 1, "Codex installer deduplicates Herdr hook"

    # T-09: effort_flag template vs plain flag
    from failover import build_command
    from bootstrap import template_command
    eng = json.loads((BOOTSTRAP.parent.parent / "core" / "config" / "roles.json").read_text())
    codex = build_command("codex", "gpt-5.6-terra", "high", eng["engines"])
    assert "-c" in codex and "model_reasoning_effort=high" in codex and "--reasoning-effort" not in codex, codex
    assert build_command("claude", "opus", "high", eng["engines"])[-2:] == ["--effort", "high"]
    one_role = {"engines": eng["engines"], "roles": {"r": {"effort": "high", "chain": [{"engine": "codex", "model": "gpt-5.6-terra"}]}}}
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

    # Codex hook ensures Bash dispatches retain the current Herdr parent.
    codex_input = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "hc run --bg --name dev-demo developer 'brief'"}}
    hook_env = {**os.environ, "HC_TERMINAL_ID": "lead-demo"}
    out = subprocess.run([sys.executable, str(hook_script_path)], input=json.dumps(codex_input),
                         capture_output=True, text=True, check=True, env=hook_env).stdout.strip()
    codex_result = json.loads(out)
    updated = codex_result["hookSpecificOutput"]["updatedInput"]["command"]
    assert "hc run --parent \"$HC_TERMINAL_ID\" --bg" in updated, "Codex hook adds explicit Herdr parent"

    explicit_parent = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                       "tool_input": {"command": "hc run --parent lead-explicit --bg --name dev-demo developer 'brief'"}}
    out = subprocess.run([sys.executable, str(hook_script_path)], input=json.dumps(explicit_parent),
                         capture_output=True, text=True, check=True, env=hook_env).stdout.strip()
    assert (json.loads(out) if out else {}) == {}, "Codex hook leaves explicit Herdr parent unchanged"

    hook_env.pop("HC_TERMINAL_ID", None)
    out = subprocess.run([sys.executable, str(hook_script_path)], input=json.dumps(codex_input),
                         capture_output=True, text=True, check=True, env=hook_env).stdout.strip()
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny", "Codex hook blocks detached Herdr dispatch"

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
    commit_res = subprocess.run(["git", "-C", str(proj), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "should fail check"],
                                capture_output=True, text=True)
    assert commit_res.returncode != 0, "failing check blocks git commit"
    assert "Pre-commit check commands failed" in commit_res.stderr

    (proj / "AGENTS.md").write_text("| Fact | Value |\n|---|---|\n| Check commands (must pass before any commit) | `python3 -c 'import sys; sys.exit(0)'` |\n")
    run(proj, home, "--pre-commit-checks")
    commit_res = subprocess.run(["git", "-C", str(proj), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "should pass check"],
                                capture_output=True, text=True)
    assert commit_res.returncode == 0, "passing check allows git commit"

    # Test Custom Role-by-Role (--configure with option 6)
    configure_input = "6\n3\n1\n" + "\n" * 20
    configured_out = run(proj, home, "--configure", input_text=configure_input)
    configured_roles = json.loads((proj / ".agents" / "roles.json").read_text())
    assert configured_roles["roles"]["pm"]["chain"][0] == {
        "engine": "codex", "model": "gpt-5.6-terra"
    }, "--configure promotes selected engine and model for a role"
    assert any(c["engine"] == "claude" for c in configured_roles["roles"]["pm"]["chain"][1:]), "--configure preserves failover chain"
    assert "Engine [1]:" in configured_out and "Model [" in configured_out, "--configure prompts for engine and model"

    # Test All AGY preset (--preset all-agy) with gemini-4-hydrogen across roles
    run(proj, home, "--preset", "all-agy")
    agy_roles = json.loads((proj / ".agents" / "roles.json").read_text())
    for role_name, rcfg in agy_roles["roles"].items():
        assert rcfg["chain"][0]["engine"] == "agy", f"{role_name} primary is agy"
        assert rcfg["chain"][0]["model"] == "gemini-4-hydrogen", f"{role_name} model is gemini-4-hydrogen"
        engines_in_chain = [c["engine"] for c in rcfg["chain"]]
        assert "claude" in engines_in_chain and "codex" in engines_in_chain, f"{role_name} has full fallback chain"

    # Test Two-Engine Mix preset (claude-agy)
    run(proj, home, "--preset", "claude-agy")
    mix_roles = json.loads((proj / ".agents" / "roles.json").read_text())
    assert mix_roles["roles"]["developer"]["chain"][0]["engine"] == "claude"
    assert mix_roles["roles"]["developer"]["chain"][1]["engine"] == "agy"
    assert mix_roles["roles"]["developer"]["chain"][1]["model"] == "gemini-4-hydrogen"
    assert mix_roles["roles"]["developer"]["chain"][2]["engine"] == "codex"

    # Test Failover script dry run
    failover_out = subprocess.run([
        sys.executable, str(FAILOVER), "dev-T01", "--target", str(proj), "--dry-run"
    ], capture_output=True, text=True, check=True).stdout
    assert "Worker 'dev-T01' (Role: developer)" in failover_out
    assert "Fallback engine: agy (model: gemini-4-hydrogen)" in failover_out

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
        "open(d + '/log', 'a').write('\\t'.join(sys.argv[1:]).replace('\\n', ' ') + '\\n')\n"
        "if sys.argv[1] == 'get':\n"
        "    if not os.path.exists(d + '/get.json'): sys.exit(1)\n"
        "    sys.stdout.write(open(d + '/get.json').read())\n"
        "if sys.argv[1] == 'run' and os.path.exists(d + '/run_fails'): sys.exit(int(open(d + '/run_fails').read() or 1))\n"
        "if sys.argv[1] == 'run' and os.path.exists(d + '/run_out'): sys.stdout.write(open(d + '/run_out').read())\n"
    )
    (fake / "hc").chmod(0o755)
    fake_git = tmp / "fakegit"
    fake_git.mkdir()
    real_git = shutil.which("git")
    (fake_git / "git").write_text(
        "#!/usr/bin/env python3\n"
        "import os, sys\n"
        f"REAL_GIT = {real_git!r}\n"
        "if os.environ.get('FAIL_GIT_STATUS') and 'status' in sys.argv: sys.exit(42)\n"
        "os.execv(REAL_GIT, [REAL_GIT, *sys.argv[1:]])\n"
    )
    (fake_git / "git").chmod(0o755)

    def rotate(repo: Path, *args: str, old=None, run_fails=False, git_status_fails=False, hc_id=None, run_out=None):
        """Run rotate_worker.py for 'lead-tk'; return (returncode, hc log lines, stdout, stderr)."""
        state = tmp / "fakestate"
        shutil.rmtree(state, ignore_errors=True)
        state.mkdir()
        if old is not None:
            (state / "get.json").write_text(json.dumps(old))
        if run_fails:
            (state / "run_fails").write_text("")
        if run_out is not None:
            (state / "run_out").write_text(run_out)
        env = {**os.environ, "PATH": f"{fake_git}{os.pathsep}{fake}{os.pathsep}{os.environ['PATH']}", "FAKE_HC_DIR": str(state)}
        if git_status_fails:
            env["FAIL_GIT_STATUS"] = "1"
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
    assert not any("herdr" in a or "where" in a for a in run_argv[:-1]), run_argv
    assert log.index(next(l for l in log if l[0] == "get")) < log.index(next(l for l in log if l[0] == "kill")), "get before kill"
    # spawned with the role's engine, model and effort from roles.json, not the bare template name
    assert shutil.which("claude") in run_argv and "tech-lead" not in run_argv[-8:-1], run_argv
    assert ["--model", "opus", "--effort", "high"] == run_argv[-5:-1], run_argv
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
    assert "--parent" not in run_argv and "Report to your parent terminal" not in run_argv[-1], run_argv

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
    (rrepo / ".worktrees" / "tk" / "dirty.txt").unlink()

    # T-01: rotation resolves the authoritative target AGENTS.md repos/apps boundary.
    def commit(repo: Path, message: str = "init"):
        git(repo, "-c", "user.name=t", "-c", "user.email=t", "add", ".")
        git(repo, "-c", "user.name=t", "-c", "user.email=t", "commit", "-qm", message)

    def listed_repos(*paths: str):
        (rrepo / "AGENTS.md").write_text(
            "| Fact | Value |\n|---|---|\n| Repos / apps | " + " ".join(f"`{p}`" for p in paths) + " |\n"
        )

    repo_a, repo_b = rrepo / "repo-a", rrepo / "repo-b"
    for repo in (repo_a, repo_b):
        repo.mkdir()
        git(repo, "init", "-q")
        (repo / "tracked.txt").write_text("clean\n")
        commit(repo)

    # (a) only listed repos are checked: dirty enclosing root is irrelevant.
    listed_repos("repo-a")
    (rrepo / "root-dirty.txt").write_text("x")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 0 and "CLEAN" in out, out

    # (b) a task worktree is preferred and reported with its dirty-file count.
    git(repo_a, "worktree", "add", "-q", str(repo_a / ".worktrees" / "tk"), "-b", "feature/tk")
    (repo_a / ".worktrees" / "tk" / "dirty.txt").write_text("x")
    code, log, out, _ = rotate(rrepo, old=canned)
    assert code == 1 and not any(row[0] == "kill" for row in log), (out, log)
    assert "repo-a/.worktrees/tk: 1 uncommitted (dirty.txt)" in out, out
    (repo_a / ".worktrees" / "tk" / "dirty.txt").unlink()

    # (c) only a dirty listed repo appears in the refusal.
    listed_repos("repo-a", "repo-b")
    (repo_b / "dirty.txt").write_text("x")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 1 and "repo-b: 1 uncommitted (dirty.txt)" in out and "repo-a:" not in out, out
    (repo_b / "dirty.txt").unlink()

    # (d-f) bad listed paths and malformed metadata fail closed, never clean.
    listed_repos("missing")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 1 and "boundary unknown: missing (path missing)" in out and "CLEAN" not in out, out
    (rrepo / "plain").mkdir()
    listed_repos("plain")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 1 and "boundary unknown: plain (not a git work tree)" in out and "CLEAN" not in out, out
    listed_repos("repo-a")
    code, _, out, _ = rotate(rrepo, old=canned, git_status_fails=True)
    assert code == 1 and "boundary unknown: repo-a/.worktrees/tk (git status failed)" in out and "CLEAN" not in out, out
    (rrepo / "AGENTS.md").write_text("| Fact | Value |\n|---|---|\n| Repos / apps | repo-a |\n")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 1 and "boundary unknown: AGENTS.md (malformed Repos / apps row)" in out and "CLEAN" not in out, out

    # (g) no row preserves the original target-only fallback.
    (rrepo / "AGENTS.md").write_text("| Fact | Value |\n|---|---|\n| Package manager | `python3` |\n")
    commit(rrepo, "add agents")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 0 and "CLEAN" in out, out

    # (h) the fallback boundary is the task worktree; task-plan dirt is exempt (D-4), other paths are not.
    wt = rrepo / ".worktrees" / "tk"
    progress = wt / "docs" / "task-plans" / "tk" / "PROGRESS.md"
    progress.write_text("dirty\n")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 0 and "CLEAN" in out, out
    (progress.parent / "handoff-x.md").write_text("new\n")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 0 and "CLEAN" in out, out
    (wt / "docs" / "other.md").write_text("x")
    code, _, out, _ = rotate(rrepo, old=canned)
    assert code == 1 and ".worktrees/tk: 1 uncommitted (docs/other.md)" in out, out
    (wt / "docs" / "other.md").unlink()
    (progress.parent / "handoff-x.md").unlink()
    git(wt, "checkout", "--", "docs/task-plans/tk/PROGRESS.md")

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

    # T-06: rotate undelivered first_message handling
    blocked_out = json.dumps({"first_message": {"sent": False, "reason": "t9 is blocked (permission)"}})
    code, log, out, _ = rotate(rrepo, "--force", "--alert-to", "t77", old=canned, run_out=blocked_out)
    sends = [l for l in log if l[0] == "send"]
    assert code == 0 and "⚠️ First message NOT delivered to lead-tk: t9 is blocked (permission)" in out, out
    assert len(sends) == 1 and sends[0][1] == "t77" and "NEEDS_USER:" in sends[0][2] and "did not receive its brief" in sends[0][2], log

    code, log, out, _ = rotate(rrepo, "--force", old=canned, run_out=blocked_out)
    sends = [l for l in log if l[0] == "send"]
    assert code == 0 and "⚠️ First message NOT delivered to lead-tk: t9 is blocked (permission)" in out, out
    assert len(sends) == 1 and sends[0][1] == "t142" and "NEEDS_USER:" in sends[0][2] and "did not receive its brief" in sends[0][2], log

    for ro in (json.dumps({"first_message": {"sent": True}}), "{}", "not json"):
        code, log, out, _ = rotate(rrepo, "--force", old=canned, run_out=ro)
        assert code == 0 and not any(l[0] == "send" for l in log) and "First message NOT delivered" not in out, (ro, log, out)

    # Failover with fake hc and fake engine binaries (absolute path expected in `hc run`)
    FAILOVER_PY = Path(__file__).resolve().parent / "failover.py"
    engbin = tmp / "engbin"
    engbin.mkdir()
    for eng in ("claude", "agy", "codex"):
        (engbin / eng).write_text("#!/bin/sh\n")
        (engbin / eng).chmod(0o755)
    pyb = tmp / "pybin"  # hermetic PATH tail: only python3 (fake hc shebang), no real engines
    pyb.mkdir()
    (pyb / "python3").symlink_to(sys.executable)
    fo_home = tmp / "fohome"
    (fo_home / ".config" / "herdr-core" / "templates").mkdir(parents=True)
    (fo_home / ".config" / "herdr-core" / "templates" / "developer.md").write_text("---\nname: developer\n---\nTMPL-BODY-XYZ\n")

    def failover(*args: str, old=None, home=fo_home, hc_id=None, base_path=None, bins=engbin, run_rc=None, run_out=None):
        state = tmp / "fakestate"
        shutil.rmtree(state, ignore_errors=True)
        state.mkdir()
        if old is not None:
            (state / "get.json").write_text(json.dumps(old))
        if run_rc is not None:
            (state / "run_fails").write_text(str(run_rc))
        if run_out is not None:
            (state / "run_out").write_text(run_out)
        env = {**os.environ, "PATH": f"{fake}{os.pathsep}{bins}{os.pathsep}{base_path or os.environ['PATH']}",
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
    assert "task=tk" in run_argv and "role=developer" in run_argv and not any("herdr" in a or a == "where" for a in run_argv[:-1]), run_argv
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
    code, log, out = failover("--to", "agy", old=fo_old, base_path=str(pyb))
    assert code == 1 and "not found on PATH" in out and not any(l[0] in ("kill", "run") for l in log), (code, out, log)
    (engbin / "agy").write_text("#!/bin/sh\n")
    (engbin / "agy").chmod(0o755)
    # 4. exhausted chain (already on the last engine) returns 2 and spawns nothing
    code, log, out = failover(old={**fo_old, "argv": [str(engbin / "codex")]})
    assert code == 2 and not any(l[0] in ("kill", "run") for l in log), (code, log)
    # T-01a: no configured engine binary on PATH -> rc 1, nothing killed/removed/spawned
    nobins = tmp / "nobins"
    nobins.mkdir()
    code, log, out = failover(old=fo_old, bins=nobins, base_path=str(pyb))
    assert code == 1 and "none of the configured engine binaries" in out and not any(l[0] in ("kill", "rm", "run") for l in log), (code, out, log)
    # T-01b: only the LAST chain engine installed -> chosen (not a bare/absent one)
    lastonly = tmp / "lastonly"
    lastonly.mkdir()
    (lastonly / "codex").symlink_to(engbin / "codex")
    code, log, out = failover(old=fo_old, bins=lastonly, base_path=str(pyb))
    run_argv = next(l for l in log if l[0] == "run")
    assert code == 0 and run_argv[run_argv.index("role=developer") + 1] == str(lastonly / "codex"), (code, out, run_argv)
    # T-01d: hc run fails (rc 2) -> failover rc 3 with the old worker already removed
    code, log, out = failover(old=fo_old, run_rc=2)
    assert code == 3 and "hc run failed (rc 2) spawning dev-T01 on agy" in out and "old worker was already removed" in out, (code, out)
    assert [l[0] for l in log if l[0] in ("kill", "rm", "run")] == ["kill", "rm", "run"], log

    # T-06: failover undelivered first_message handling
    code, log, out = failover(old=fo_old, run_out=blocked_out)
    sends = [l for l in log if l[0] == "send"]
    assert code == 0 and "⚠️ First message NOT delivered to dev-T01: t9 is blocked (permission)" in out, out
    assert len(sends) == 1 and sends[0][1] == "t142" and "NEEDS_USER:" in sends[0][2] and "did not receive its brief" in sends[0][2], log

    for ro in (json.dumps({"first_message": {"sent": True}}), "{}", "not json"):
        code, log, out = failover(old=fo_old, run_out=ro)
        assert code == 0 and not any(l[0] == "send" for l in log) and "First message NOT delivered" not in out, (ro, log, out)

    # Unit tests for rotate_worker.undelivered_reason and undelivered_alert
    from rotate_worker import undelivered_alert, undelivered_reason
    assert undelivered_reason('{"first_message":{"sent":false,"reason":"r"}}') == "r"
    assert undelivered_reason('{"first_message":{"sent":false}}') == "unknown"
    assert undelivered_reason('{"first_message":{"sent":false,"reason":null}}') == "unknown"
    assert undelivered_reason('{"first_message":{"sent":false,"reason":""}}') == "unknown"
    assert undelivered_reason('{"first_message":{"sent":true}}') is None
    assert undelivered_reason('{}') is None
    assert undelivered_reason('') is None
    assert undelivered_reason('not json') is None
    assert undelivered_reason('[]') is None
    assert undelivered_reason('null') is None
    assert undelivered_reason('123') is None
    assert undelivered_reason('{"first_message":"string"}') is None
    assert undelivered_reason('{"first_message":null}') is None
    assert undelivered_alert("dev-T01", "some reason") == "dev-T01 did not receive its brief (some reason). Run hc read dev-T01, resolve the dialog, then resend the brief. Not resent automatically."

    # `agentkit supervise` (AI Agent Supervisor) with a fake `hc`: `get` reads per-name state files, `run` is logged.
    suphc = tmp / "suphc"
    suphc.mkdir()
    (suphc / "hc").write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        "d = os.environ['FAKE_HC_DIR']\n"
        "open(d + '/log', 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "if sys.argv[1] == 'get':\n"
        "    f = d + '/live-' + sys.argv[-1]\n"
        "    if not os.path.exists(f): sys.exit(1)\n"
        "    print(json.dumps({'state': 'live', 'address': open(f).read() or None}))\n"
        "if sys.argv[1] == 'run':\n"
        "    n = sys.argv[sys.argv.index('--name') + 1]\n"
        "    if os.path.exists(d + '/fail-' + n): sys.exit(1)\n"
        "    open(d + '/live-' + n, 'w').write('addr-' + n)\n"
    )
    (suphc / "hc").chmod(0o755)
    srepo = tmp / "srepo"
    srepo.mkdir()
    splan = srepo / "docs" / "task-plans" / "st"

    def supervise(*args, live=(), brief=True, hc_id="pm0", fail=()):
        """Run `bootstrap.py supervise`; return (rc, hc run rows, supervisor.log text, stdout, stderr)."""
        state = tmp / "supstate"
        shutil.rmtree(state, ignore_errors=True)
        state.mkdir()
        for n in live:
            (state / f"live-{n}").write_text("")
        for n in fail:
            (state / f"fail-{n}").write_text("")
        shutil.rmtree(splan, ignore_errors=True)
        env = {**os.environ, "PATH": f"{suphc}{os.pathsep}{os.environ['PATH']}", "FAKE_HC_DIR": str(state), "HOME": str(tmp / "suphome")}
        env.pop("HC_TERMINAL_ID", None)
        if hc_id:
            env["HC_TERMINAL_ID"] = hc_id
        res = subprocess.run([sys.executable, str(BOOTSTRAP), "supervise", "st", "--lead", "lead-st", "--pm", "pm0",
                              "--target", str(srepo), *(["--brief", "BRIEF-X"] if brief else []), *args],
                             env=env, capture_output=True, text=True)
        log = state / "log"
        rows = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
        slog = splan / "supervisor.log"
        return res.returncode, [r for r in rows if r[0] == "run"], slog.read_text() if slog.is_file() else "", res.stdout, res.stderr

    # dry-run: prints the planned supervisor (and lead) run, spawns nothing
    code, runs, slog, out, _ = supervise("--dry-run")
    assert code == 0 and not runs and not slog, (code, runs, slog)
    assert '--parent "$HC_TERMINAL_ID"' in out and "role=supervisor" in out and "sup-st" in out and "role=tech-lead" in out and "--parent <sup address>" in out, out

    # spawn: supervisor (parent = $HC_TERMINAL_ID) then the Lead (parent = supervisor), both logged
    code, runs, slog, out, err = supervise()
    assert code == 0, (out, err)
    assert "Spawned AI Supervisor sup-st (role: supervisor) for task st" in out, out
    assert runs[0][:10] == ["run", "--bg", "--name", "sup-st", "--parent", "pm0", "--cwd", str(srepo.resolve()), "--label", "task=st"], runs
    assert runs[0][-3:-1] == ["role=supervisor", "supervisor"] and "Your Tech Lead is lead-st" in runs[0][-1], runs[0]
    assert runs[1][3:6] == ["lead-st", "--parent", "addr-sup-st"] and runs[1][-3:] == ["role=tech-lead", "tech-lead", "BRIEF-X"], runs[1]
    assert " SPAWNED sup-st" in slog and " SPAWNED lead-st" in slog, slog

    # supervisor brief carries the COMPLETE / HARD-HALT / cold-resume duties
    assert all(x in runs[0][-1] for x in ('COMPLETE: st', "HARD-HALT", "persist-steering st")), runs[0][-1]
    assert "RESTART" not in runs[0][-1], "with --brief the cold-resume clause is omitted"
    _, runs_nb, _, _, _ = supervise(brief=False)
    assert all(x in runs_nb[0][-1] for x in ("RESTART lead-st", "Resume task st")), runs_nb[0][-1]

    # no $HC_TERMINAL_ID: the supervisor run has no --parent
    code, runs, _, _, _ = supervise(hc_id=None)
    assert code == 0 and "--parent" not in runs[0][:-1], runs[0][:-1]

    # Lead spawn fails: rc != 0 and FAILED is logged
    code, runs, slog, _, err = supervise(fail=["lead-st"])
    assert code != 0 and " FAILED lead-st" in slog and "could not spawn lead-st" in err, (code, slog, err)

    # supervisor already live: refuse, spawn nothing
    code, runs, _, _, err = supervise(live=["sup-st"])
    assert code == 1 and "terminal 'sup-st' is already live" in err and not runs, (code, err, runs)

    # Lead already live: ATTACHED, only the supervisor is spawned
    code, runs, slog, _, _ = supervise(live=["lead-st"])
    assert code == 0 and len(runs) == 1 and "role=supervisor" in runs[0] and " ATTACHED lead-st" in slog, (runs, slog)

    # no --brief: the Lead is left alone
    code, runs, slog, _, _ = supervise(brief=False)
    assert code == 0 and len(runs) == 1 and "lead-st" not in slog, (runs, slog)

    # the legacy --mode flag is gone
    code, _, _, _, err = supervise("--mode", "agent")
    assert code != 0 and "--mode" in err, err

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

    # role-skills.md is regenerated on --update; SKILL_INVENTORY.md hand edits survive
    generated = rs.read_text()
    rs.write_text("hand edit")
    inv = proj / "docs" / "SKILL_INVENTORY.md"
    inv.write_text("inventory edit")
    run(proj, home, "--update")
    assert rs.read_text() == generated, "--update regenerates role-skills.md"
    assert inv.read_text() == "inventory edit", "--update keeps SKILL_INVENTORY.md"
    proj_roles = proj / ".agents" / "roles.json"
    pr = json.loads(proj_roles.read_text())
    pr["roles"]["reviewer"]["chain"][0] = {"engine": "claude", "model": "opus"}
    proj_roles.write_text(json.dumps(pr))
    run(proj, home)
    assert "| reviewer | claude | opus |" in rs.read_text(), "engine/model follow the project roles.json"
    assert ".agents/roles.json" in rs.read_text().splitlines()[0], "header names the project roles file"

    # R-1: --update appends missing built-in roles/engines to an existing roles.json
    mig = tmp / "mig"
    mig.mkdir()
    builtin = json.loads((BOOTSTRAP.parent.parent / "core" / "config" / "roles.json").read_text())
    custom = {"engines": {"claude": {"cmd": "mine"}},
              "roles": {"developer": {"chain": [{"engine": "codex", "model": "custom"}]}}}
    mig_roles = mig / ".agents" / "roles.json"
    mig_roles.parent.mkdir()
    mig_roles.write_text(json.dumps(custom))
    raw = mig_roles.read_bytes()
    run(mig, home)
    assert mig_roles.read_bytes() == raw, "no --update leaves roles.json byte-identical"
    out = run(mig, home, "--update")
    merged = json.loads(mig_roles.read_text())
    assert "roles.json: added" in out and "ba" in out and "architect" in out
    assert "ba" in merged["roles"] and "architect" in merged["roles"], "--update adds missing built-in roles"
    assert merged["roles"]["developer"] == custom["roles"]["developer"], "existing role unchanged"
    assert merged["engines"]["claude"] == {"cmd": "mine"} and "agy" in merged["engines"], "engines merged additively"
    assert list(merged["roles"])[0] == "developer", "existing order kept"
    after = mig_roles.read_bytes()
    assert "up to date" in run(mig, home, "--update") and mig_roles.read_bytes() == after, "second --update changes nothing"
    home2 = tmp / "home2"
    home2.mkdir()
    run(mig, home2, "--update", path=stub_path)
    for r in ("ba", "architect"):
        assert tpl_cmd(home2, r) == want_cmd(merged, r), f"R-1 merged {r} feeds template command"
    mig_roles.write_text("{not json")
    bad = mig_roles.read_bytes()
    assert "WARNING" in run(mig, home, "--update") and mig_roles.read_bytes() == bad, "malformed roles.json untouched"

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

import copy  # noqa: E402
import failover, rotate_worker  # noqa: E402
from bootstrap import apply_profile  # noqa: E402

core_roles = json.loads((BOOTSTRAP.parent.parent / "core" / "config" / "roles.json").read_text())
want = {"ba": ["claude/sonnet", "agy/gemini-4-hydrogen", "codex/gpt-5.6-terra"],
        "architect": ["claude/opus", "codex/gpt-5.6-terra", "agy/gemini-4-hydrogen"]}
for r, w in want.items():
    cfg = core_roles["roles"][r]
    assert [f"{c['engine']}/{c['model']}" for c in cfg["chain"]] == w and cfg["effort"] == "high", f"core {r} chain"
for preset in ("all-claude", "all-agy", "all-codex", "mix", "balanced", "claude-agy", "agy-codex", "claude-codex"):
    applied = apply_profile(copy.deepcopy(core_roles), preset)
    for r in want:
        chain = applied["roles"][r]["chain"]
        assert len({c["engine"] for c in chain}) == 3 and all(c["model"] for c in chain), f"{preset}/{r} chain"
for p_, first in (("all-claude", "claude"), ("all-agy", "agy"), ("all-codex", "codex")):
    a = apply_profile(copy.deepcopy(core_roles), p_)
    assert all(c["chain"][0]["engine"] == first for c in a["roles"].values()), f"{p_} first engine"
assert [c["engine"] for c in apply_profile(copy.deepcopy(core_roles), "mix")["roles"]["architect"]["chain"]] == ["claude", "codex", "agy"], "mix architect order"
assert [c["engine"] for c in apply_profile(copy.deepcopy(core_roles), "claude-codex")["roles"]["ba"]["chain"]] == ["codex", "claude", "agy"], "claude-codex ba order"
assert [c["engine"] for c in apply_profile(copy.deepcopy(core_roles), "claude-agy")["roles"]["supervisor"]["chain"]] == ["claude", "agy", "codex"], "claude-agy supervisor order"
assert [c["engine"] for c in apply_profile(copy.deepcopy(core_roles), "agy-codex")["roles"]["supervisor"]["chain"]] == ["agy", "codex", "claude"], "agy-codex supervisor order"
assert [c["engine"] for c in apply_profile(copy.deepcopy(core_roles), "claude-codex")["roles"]["supervisor"]["chain"]] == ["codex", "claude", "agy"], "claude-codex supervisor order"

for mod in (failover, rotate_worker):
    for name, role in {"ba-x": "ba", "architect-x": "architect", "rev-x": "reviewer", "interview-x": "interviewer",
                       "dev-x": "developer", "lead-x": "tech-lead", "qa-x": "qa", "pm": "pm"}.items():
        assert mod.infer_role(name) == role, f"{mod.__name__}.infer_role({name!r})"

# --- Ticket T-05: Quality Verification & Steering Persistence Helpers Tests ---
from persist_steering import persist_steering  # noqa: E402
from check_quality import check_quality  # noqa: E402

with tempfile.TemporaryDirectory() as qtmp:
    qtmp = Path(qtmp)
    task_name = "test-steering-task"

    # 1. Test persist_steering
    ev1 = persist_steering(task_name, "Steer 1 directive", sender="pm", target=qtmp)
    assert ev1["seq"] == 1 and ev1["id"] == "S-01" and ev1["sender"] == "pm"
    st_jsonl = qtmp / "docs" / "task-plans" / task_name / "steering.jsonl"
    st_md = qtmp / "docs" / "task-plans" / task_name / "clarifications.md"
    assert st_jsonl.exists() and st_md.exists()
    lines = [json.loads(l) for l in st_jsonl.read_text().splitlines() if l.strip()]
    assert len(lines) == 1 and lines[0]["text"] == "Steer 1 directive"
    assert "## Steering Updates" in st_md.read_text() and "[S-01]" in st_md.read_text()

    ev2 = persist_steering(task_name, "Steer 2 directive", sender="human", target=qtmp)
    assert ev2["seq"] == 2 and ev2["id"] == "S-02"
    lines2 = [json.loads(l) for l in st_jsonl.read_text().splitlines() if l.strip()]
    assert len(lines2) == 2 and lines2[1]["seq"] == 2
    assert "[S-02]" in st_md.read_text() and "(from human)" in st_md.read_text()

    # Test agentkit persist-steering CLI
    proc_cli = subprocess.run(
        [sys.executable, str(BOOTSTRAP), "persist-steering", task_name, "--text", "Steer 3 from CLI", "--target", str(qtmp)],
        capture_output=True,
        text=True,
    )
    assert proc_cli.returncode == 0, f"persist-steering CLI failed: {proc_cli.stderr}"
    lines3 = [json.loads(l) for l in st_jsonl.read_text().splitlines() if l.strip()]
    assert len(lines3) == 3 and lines3[2]["seq"] == 3 and lines3[2]["text"] == "Steer 3 from CLI"

    # Non-ASCII steering text round-trips; a second persist re-reads the jsonl as UTF-8
    ev_u = persist_steering(task_name, "caf\u00e9 \u2014 \u201cquoted\u201d \U0001F680", sender="pm", target=qtmp)
    ev_u2 = persist_steering(task_name, "next", sender="pm", target=qtmp)
    assert ev_u2["seq"] == ev_u["seq"] + 1
    assert json.loads(st_jsonl.read_text(encoding="utf-8").splitlines()[-2])["text"] == ev_u["text"]

    # 2. Test check_quality (all 4 gates pass)
    git_repo = qtmp / "repo"
    git_repo.mkdir()
    git(git_repo, "init", "-q", "-b", "master")
    git(git_repo, "config", "user.name", "Developer")
    git(git_repo, "config", "user.email", "dev@example.com")
    (git_repo / "AGENTS.md").write_text(
        "| Fact | Value |\n"
        "|---|---|\n"
        "| Base branch (PRs target it, features branch from it) | `master` |\n"
        "| Check commands (must pass before any commit) | `python3 -c 'exit(0)'` |\n"
    )
    git(git_repo, "add", "AGENTS.md")
    git(git_repo, "commit", "-q", "-m", "chore: initial commit")
    git(git_repo, "checkout", "-q", "-b", "feature/my-task")
    (git_repo / "app.py").write_text("print('hello')\n")
    git(git_repo, "add", "app.py")
    git(git_repo, "commit", "-q", "-m", "feat(app): add application script")

    # Clean working tree + permitted task artifact
    task_notes = git_repo / "docs" / "task-plans" / "my-task" / "PROGRESS.md"
    task_notes.parent.mkdir(parents=True, exist_ok=True)
    task_notes.write_text("# Progress\n")

    res_pass = check_quality("my-task", target=git_repo)
    assert res_pass["passed"] is True, f"Expected all gates to pass: {res_pass}"
    assert res_pass["gates"]["gate1_checks"]["passed"] is True
    assert res_pass["gates"]["gate2_clean_tree"]["passed"] is True
    assert res_pass["gates"]["gate3_scope_isolation"]["passed"] is True
    assert res_pass["gates"]["gate4_commit_hygiene"]["passed"] is True

    # 3. Test check_quality failure scenarios
    # Gate 1 fail: Check commands fail
    (git_repo / "AGENTS.md").write_text(
        "| Fact | Value |\n"
        "|---|---|\n"
        "| Base branch (PRs target it, features branch from it) | `master` |\n"
        "| Check commands (must pass before any commit) | `python3 -c 'exit(1)'` |\n"
    )
    git(git_repo, "add", "AGENTS.md")
    git(git_repo, "commit", "-q", "-m", "chore: fail check command")
    res_g1_fail = check_quality("my-task", target=git_repo)
    assert res_g1_fail["passed"] is False
    assert res_g1_fail["gates"]["gate1_checks"]["passed"] is False

    # Restore passing check command
    (git_repo / "AGENTS.md").write_text(
        "| Fact | Value |\n"
        "|---|---|\n"
        "| Base branch (PRs target it, features branch from it) | `master` |\n"
        "| Check commands (must pass before any commit) | `python3 -c 'exit(0)'` |\n"
    )
    git(git_repo, "add", "AGENTS.md")
    git(git_repo, "commit", "-q", "-m", "chore: restore check command")

    # Gate 2 fail: Dirty working tree (uncommitted codebase file)
    (git_repo / "untracked.py").write_text("# dirty")
    res_g2_fail = check_quality("my-task", target=git_repo)
    assert res_g2_fail["passed"] is False
    assert res_g2_fail["gates"]["gate2_clean_tree"]["passed"] is False
    (git_repo / "untracked.py").unlink()

    # Gate 2: a directory-level status entry outside the task prefix must fail
    # (real git emits file paths with -u, so stub git status to hit the dir branch)
    import check_quality as _cq
    (git_repo / "docs" / "other").mkdir(parents=True)
    (git_repo / "docs" / "other" / "x.md").write_text("x")
    _real_co = _cq.subprocess.check_output
    _cq.subprocess.check_output = lambda *a, **k: "?? docs/\n"
    try:
        res_dir = _cq.check_gate2_clean_tree(git_repo, "my-task")
    finally:
        _cq.subprocess.check_output = _real_co
    assert res_dir["passed"] is False, res_dir
    shutil.rmtree(git_repo / "docs" / "other")

    # Gate 3 fail: Wrong branch / scope isolation
    git(git_repo, "checkout", "-q", "-b", "random-branch")
    res_g3_fail = check_quality("my-task", target=git_repo)
    assert res_g3_fail["passed"] is False
    assert res_g3_fail["gates"]["gate3_scope_isolation"]["passed"] is False
    git(git_repo, "checkout", "-q", "feature/my-task")

    # Gate 4 fail: Invalid commit format
    (git_repo / "dummy.txt").write_text("dummy")
    git(git_repo, "add", "dummy.txt")
    git(git_repo, "commit", "-q", "-m", "invalid commit format not conventional")
    res_g4_format_fail = check_quality("my-task", target=git_repo)
    assert res_g4_format_fail["passed"] is False
    assert res_g4_format_fail["gates"]["gate4_commit_hygiene"]["passed"] is False

    # Gate 4 fail: Lead direct implementation author attribution
    git(git_repo, "commit", "--amend", "-q", "--author=lead-my-task <lead@example.com>", "-m", "feat: valid conventional commit")
    res_g4_author_fail = check_quality("my-task", target=git_repo)
    assert res_g4_author_fail["passed"] is False
    assert res_g4_author_fail["gates"]["gate4_commit_hygiene"]["passed"] is False
    assert len(res_g4_author_fail["gates"]["gate4_commit_hygiene"]["author_violations"]) > 0

    # 4. Verify CLI subcommands and --help
    help_cq = subprocess.run([sys.executable, str(BOOTSTRAP), "check-quality", "--help"], capture_output=True, text=True)
    assert help_cq.returncode == 0 and "Pre-Rotation Quality Gate" in help_cq.stdout

    help_ps = subprocess.run([sys.executable, str(BOOTSTRAP), "persist-steering", "--help"], capture_output=True, text=True)
    assert help_ps.returncode == 0 and "Persist human / PM steering" in help_ps.stdout

# T-06: agentkit sidecars with a stateful fake `hc` (rm drops the row from ls.json unless rm_fails exists)
with tempfile.TemporaryDirectory() as _sc_tmp:
    tmp = Path(_sc_tmp)
    sc_hc = tmp / "schc"
    sc_hc.mkdir()
    (sc_hc / "hc").write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        "d = os.environ['FAKE_HC_DIR']\n"
        "open(d + '/log', 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "c = sys.argv[1]\n"
        "if c == 'ls':\n"
        "    if os.path.exists(d + '/ls_fails'): sys.exit(1)\n"
        "    want = dict(a.split('=', 1) for i, a in enumerate(sys.argv) if i and sys.argv[i - 1] == '--label')\n"
        "    rows = [{k: v for k, v in t.items() if k != '_labels'} for t in json.load(open(d + '/ls.json'))['terminals']\n"
        "            if all(t.get('_labels', {}).get(k) == v for k, v in want.items())]\n"
        "    sys.stdout.write(json.dumps({'terminals': rows}))\n"
        "elif c == 'rm' and not os.path.exists(d + '/rm_fails'):\n"
        "    j = json.load(open(d + '/ls.json')); j['terminals'] = [t for t in j['terminals'] if t['name'] != sys.argv[2]]\n"
        "    json.dump(j, open(d + '/ls.json', 'w'))\n"
        "elif c == 'kill': sys.exit(3)\n"
    )
    (sc_hc / "hc").chmod(0o755)
    SIDECARS = Path(__file__).resolve().parent / "teardown_sidecars.py"
    sc_repo = tmp / "screpo"


    def sidecars(terms, files=(), fail=None, task="tk"):
        """Run teardown_sidecars.py; return (rc, stdout, hc log rows)."""
        shutil.rmtree(sc_repo, ignore_errors=True)
        state = tmp / "scstate"
        shutil.rmtree(state, ignore_errors=True)
        state.mkdir()
        for rel, text in files:
            f = sc_repo / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
        sc_repo.mkdir(exist_ok=True)
        (state / "ls.json").write_text(json.dumps({"terminals": terms}))
        if fail:
            (state / fail).write_text("")
        env = {**os.environ, "PATH": f"{sc_hc}{os.pathsep}{os.environ['PATH']}", "FAKE_HC_DIR": str(state), "HOME": str(tmp / "schome")}
        r = subprocess.run([sys.executable, str(SIDECARS), task, "--target", str(sc_repo)], env=env, capture_output=True, text=True)
        log = state / "log"
        return r.returncode, r.stdout, [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []


    def term(name, role, state="live", status="idle", task="tk"):
        return {"name": name, "state": state, "status": status, "_labels": {"task": task, "role": role}}


    ba_files = [("docs/task-plans/tk/requirements.md", "r"), ("docs/task-plans/tk/handoff-ba-tk.md", "h")]
    arch_files = [("docs/task-plans/tk/architecture.md", "a"), ("docs/adrs/0001-x.md", "# X\n\nStatus: Proposed\n")]
    muts = lambda log: [r for r in log if r[0] in ("kill", "rm")]
    # (a) idle ba + artifacts -> killed + removed, PASS
    rc, out, log = sidecars([term("ba-tk", "ba")], ba_files)
    assert rc == 0 and "ba-tk: removed" in out and out.rstrip().endswith("PASS") and muts(log) == [["kill", "ba-tk"], ["rm", "ba-tk"]], (rc, out, log)
    # (b) finished architect + architecture.md + Proposed ADR -> removed (not live: no kill), PASS
    rc, out, log = sidecars([term("architect-tk", "architect", state="exited", status="done")], arch_files)
    assert rc == 0 and "architect-tk: removed" in out and muts(log) == [["rm", "architect-tk"]], (rc, out, log)
    # (c) working sidecar kept (verdict PASS is wrong here: it is verified and still listed -> FAIL)
    rc, out, log = sidecars([term("ba-tk", "ba", status="working")], ba_files)
    assert "ba-tk: kept: working" in out and not muts(log) and rc == 1, (rc, out, log)
    # (d) artifact missing / empty -> kept with path, not listed as a failure
    rc, out, log = sidecars([term("ba-tk", "ba")], [("docs/task-plans/tk/requirements.md", "r")])
    assert "kept: artifact missing docs/task-plans/tk/handoff-ba-tk.md" in out and not muts(log) and rc == 0, (rc, out, log)
    rc, out, log = sidecars([term("architect-tk", "architect")], [("docs/task-plans/tk/architecture.md", "a"), ("docs/adrs/0001-x.md", "Status: Accepted\n")])
    assert "kept: artifact missing docs/adrs/ or docs/decisions/" in out and not muts(log), (rc, out, log)
    rc, out, log = sidecars([term("ba-tk", "ba")], [("docs/task-plans/tk/requirements.md", ""), ("docs/task-plans/tk/handoff-ba-tk.md", "h")])
    assert "kept: artifact missing docs/task-plans/tk/requirements.md" in out and not muts(log), (rc, out, log)
    # (e) other task's ba, (f) same-task non-sidecar roles: untouched
    rc, out, log = sidecars([term("ba-other", "ba", task="other"), term("lead-tk", "tech-lead"), term("dev-tk", "developer"),
                             term("interview-tk", "interviewer"), term("sup-tk", "supervisor")], ba_files + arch_files)
    assert rc == 0 and out.strip() == "PASS" and not muts(log), (rc, out, log)
    # same-label-shape row of another task is not selected by the filter; only this task's ba goes
    rc, out, log = sidecars([term("ba-tk", "ba"), term("ba-other", "ba", task="other")], ba_files)
    assert rc == 0 and out.count("removed") == 1 and ["rm", "ba-other"] not in log and ["rm", "ba-tk"] in log, (rc, out, log)
    assert all("task=tk" in r and "--all" in r for r in log if r[0] == "ls"), log
    # (g) hc ls fails -> exit 2, no kill/rm
    rc, out, log = sidecars([term("ba-tk", "ba")], ba_files, fail="ls_fails")
    assert rc == 2 and not muts(log), (rc, out, log)
    # (h) rm fails and terminal still listed -> FAIL exit 1
    rc, out, log = sidecars([term("ba-tk", "ba")], ba_files, fail="rm_fails")
    assert rc == 1 and "FAIL" in out and "ba-tk" in out, (rc, out, log)
    # (i) no sidecars -> PASS
    rc, out, log = sidecars([], [])
    assert rc == 0 and out.strip() == "PASS" and not muts(log), (rc, out, log)
# T-03: a roles.json with `"roles": null` must not crash bootstrap or be rewritten; failover exit codes propagate.
with tempfile.TemporaryDirectory() as t3:
    t3 = Path(t3)
    h3, p3 = t3 / "home", t3 / "proj"
    h3.mkdir()
    p3.mkdir()
    git(p3, "init", "-q")
    (p3 / ".agents").mkdir()
    rj = p3 / ".agents" / "roles.json"
    for bad, msg in (('{"roles": null, "engines": {}}', "unexpected shape"), ("{", "invalid JSON")):
        rj.write_text(bad)
        for flags in ((), ("--update",), ("--preset", "all-claude")):
            out3 = run(p3, h3, *flags)
            assert msg in out3 and rj.read_bytes() == bad.encode(), f"{bad!r} {flags}"
    assert "--configure/--preset skipped" in out3, "preset skip note"
    pb3 = t3 / "pybin"
    pb3.mkdir()
    (pb3 / "python3").symlink_to(sys.executable)
    empty3 = t3 / "empty"
    empty3.mkdir()
    res3 = subprocess.run([sys.executable, str(BOOTSTRAP), "failover", "dev-x", "--target", str(empty3)],
                          env={**os.environ, "HOME": str(h3), "PATH": str(pb3)}, capture_output=True, text=True)
    assert res3.returncode == 1 and "none of the configured engine binaries" in res3.stdout, \
        f"agentkit failover must propagate failover.py's exit code 1, got {res3.returncode}: {res3.stdout}{res3.stderr}"

print("bootstrap self-check: OK")
