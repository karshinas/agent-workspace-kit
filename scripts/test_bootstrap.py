#!/usr/bin/env python3
"""Self-check for bootstrap.py: python3 scripts/test_bootstrap.py"""

import json
import shlex
import os
import subprocess
import sys
import tempfile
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
                                         *(shlex.split(e["effort_flag"].replace("{effort}", eff)) if "{effort}" in e["effort_flag"] else (e["effort_flag"], eff))])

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
    pm_template = (home / ".config" / "herdr-core" / "templates" / "pm.md").read_text()
    assert "command: " in pm_template and not pm_template.startswith("command: None"), "herdr template command dynamically resolved"
    interviewer_template = (home / ".config" / "herdr-core" / "templates" / "interviewer.md").read_text()
    assert "command: " in interviewer_template and not interviewer_template.startswith("command: None"), "interviewer template command dynamically resolved"
    fresh_roles = json.loads((BOOTSTRAP.parent.parent / "core" / "config" / "roles.json").read_text())
    for r, flags in (("ba", "--model sonnet --effort high"), ("architect", "--model opus --effort high")):
        assert tpl_cmd(home, r) == f"command: claude --dangerously-skip-permissions {flags}", f"{r} template command"
        assert tpl_cmd(home, r) == want_cmd(fresh_roles, r), f"{r} template matches roles.json"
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
want = {"ba": ["claude/sonnet", "agy/gemini-3.8-flash", "codex/tera"],
        "architect": ["claude/opus", "codex/tera", "agy/gemini-3.8-flash"]}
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

for mod in (failover, rotate_worker):
    for name, role in {"ba-x": "ba", "architect-x": "architect", "rev-x": "reviewer", "interview-x": "interviewer",
                       "dev-x": "developer", "lead-x": "tech-lead", "qa-x": "qa", "pm": "pm"}.items():
        assert mod.infer_role(name) == role, f"{mod.__name__}.infer_role({name!r})"

print("bootstrap self-check: OK")
