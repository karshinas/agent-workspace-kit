"""End-to-end tests for the AI Agent Supervisor CLI entry points (fake `hc` on PATH, temp HOME, no real hc)."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

BOOTSTRAP = Path(__file__).resolve().parent / "bootstrap.py"
FAKE_HC = """#!/usr/bin/env python3
import json, os, sys
d = os.environ['FAKE_HC_DIR']
open(d + '/log', 'a').write(json.dumps(sys.argv[1:]) + '\\n')
if sys.argv[1] == 'get':
    f = d + '/live-' + sys.argv[-1]
    if not os.path.exists(f): sys.exit(1)
    addr = open(f).read()
    print(json.dumps({'state': 'live', **({'address': addr} if addr else {})}))
if sys.argv[1] == 'run':
    n = sys.argv[sys.argv.index('--name') + 1]
    open(d + '/live-' + n, 'w').write('addr-' + n)
"""


def cli(*args, env=None, cwd=None):
    return subprocess.run([sys.executable, str(BOOTSTRAP), *args], env=env, cwd=cwd, capture_output=True, text=True)


class SuperviseTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        t = Path(self._t.name)
        self.bin, self.state, self.repo, self.home = t / "bin", t / "state", t / "repo", t / "home"
        for d in (self.bin, self.state, self.repo, self.home):
            d.mkdir()
        (self.bin / "hc").write_text(FAKE_HC)
        (self.bin / "hc").chmod(0o755)

    def supervise(self, *extra, live=(), path=None, hc_id="hc-term-1"):
        for n, addr in dict(live).items():
            (self.state / f"live-{n}").write_text(addr)
        env = {**os.environ, "HOME": str(self.home), "FAKE_HC_DIR": str(self.state),
               "PATH": path if path is not None else f"{self.bin}{os.pathsep}{os.environ['PATH']}"}
        env["HC_TERMINAL_ID"] = hc_id
        res = cli("supervise", "t", "--lead", "lead-t", "--pm", "pm0", "--target", str(self.repo), *extra, env=env)
        log = self.state / "log"
        runs = [r for r in map(json.loads, log.read_text().splitlines()) if r[0] == "run"] if log.exists() else []
        return res, runs

    def test_brief_spawns_supervisor_then_lead_with_log(self):
        res, runs = self.supervise("--brief", "BRIEF-X")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(runs), 2, runs)
        sup, lead = runs
        self.assertEqual(sup[sup.index("--name") + 1], "sup-t")
        self.assertEqual(sup[sup.index("--parent") + 1], "hc-term-1")  # $HC_TERMINAL_ID, not --pm (pm0)
        self.assertEqual(sup[-3:-1], ["role=supervisor", "supervisor"])
        self.assertIn("task=t", sup)
        self.assertEqual(lead[lead.index("--name") + 1], "lead-t")
        self.assertEqual(lead[lead.index("--parent") + 1], "addr-sup-t")
        self.assertEqual(lead[-3:], ["role=tech-lead", "tech-lead", "BRIEF-X"])
        log = (self.repo / "docs/task-plans/t/supervisor.log").read_text().splitlines()
        self.assertEqual([l.split(" ", 1)[1] for l in log], ["SPAWNED sup-t", "SPAWNED lead-t"])

    def test_missing_address_falls_back_to_supervisor_name(self):
        # fake hc returns no `address` for sup-t once spawned: patch run to write an empty state file
        (self.bin / "hc").write_text(FAKE_HC.replace("'addr-' + n", "''"))
        res, runs = self.supervise("--brief", "B")
        self.assertEqual(res.returncode, 0, res.stderr)
        lead = runs[1]
        self.assertEqual(lead[lead.index("--parent") + 1], "sup-t")

    def test_hc_not_on_path(self):
        res, runs = self.supervise("--brief", "B", path=str(self.repo))  # empty dir: no hc, python via sys.executable
        self.assertEqual(res.returncode, 127)
        self.assertIn("failed to execute hc", res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(runs, [])

    def test_already_live_supervisor_refused(self):
        res, runs = self.supervise("--brief", "B", live={"sup-t": "addr-x"})
        self.assertEqual(res.returncode, 1)
        self.assertIn("already live", res.stderr)
        self.assertEqual(runs, [])


class QualityAndSteeringTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.repo = Path(self._t.name) / "repo"
        self.repo.mkdir()
        self.env = {**os.environ, "HOME": self._t.name}

    def git(self, *a):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=Dev Tester", "-c", "user.email=dev@example.com", *a],
                       check=True, capture_output=True)

    def test_check_quality_clean_then_dirty(self):
        (self.repo / "AGENTS.md").write_text(
            "| Base branch (PRs target it, features branch from it) | `master` |\n"
            "| Check commands (must pass before any commit) | `true` |\n")
        self.git("init", "-q", "-b", "master")
        self.git("add", "AGENTS.md")
        self.git("commit", "-qm", "chore: init")
        self.git("checkout", "-qb", "feature/t")
        (self.repo / "a.txt").write_text("a")
        self.git("add", "a.txt")
        self.git("commit", "-qm", "feat(x): add a")

        def audit():
            return cli("check-quality", "t", "--json", "--target", str(self.repo), env=self.env)

        res = audit()
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(json.loads(res.stdout)["passed"])

        (self.repo / "stray.txt").write_text("x")
        res = audit()
        out = json.loads(res.stdout)
        self.assertEqual(res.returncode, 1)
        self.assertFalse(out["gates"]["gate2_clean_tree"]["passed"])
        self.assertEqual(out["gates"]["gate2_clean_tree"]["name"], "Clean working tree")
        (self.repo / "stray.txt").unlink()
        # another task's artifacts are not permitted
        (self.repo / "docs/task-plans/other").mkdir(parents=True)
        (self.repo / "docs/task-plans/other/x").write_text("x")
        self.assertEqual(audit().returncode, 1)
        (self.repo / "docs/task-plans/other/x").unlink()
        # untracked artifacts of this task are permitted
        (self.repo / "docs/task-plans/t").mkdir(parents=True)
        (self.repo / "docs/task-plans/t/PROGRESS.md").write_text("x")
        self.assertEqual(audit().returncode, 0)

    def multi_repo(self, dirty=None):
        """Non-git workspace root listing two sub-repos, each with .worktrees/t on feature/t."""
        root = self.repo
        (root / "AGENTS.md").write_text(
            "| Fact | Value |\n|---|---|\n| Repos / apps | `a/` `b/` |\n"
            "| Base branch (PRs target it, features branch from it) | `master` |\n")
        for n in "ab":
            r = root / n
            r.mkdir()
            run = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=Dev Tester", "-c", "user.email=dev@example.com", *a],
                                            check=True, capture_output=True)
            run("init", "-q", "-b", "master")
            (r / "f").write_text("x")
            run("add", "f")
            run("commit", "-qm", "chore: init")
            run("worktree", "add", "-q", str(r / ".worktrees/t"), "-b", "feature/t")
        if dirty:
            (root / dirty / ".worktrees/t/stray").write_text("x")

    def audit(self):
        res = cli("check-quality", "t", "--json", "--target", str(self.repo), env=self.env)
        return res.returncode, json.loads(res.stdout)["gates"]

    def test_multi_repo_non_git_root(self):
        self.multi_repo()
        (self.repo / "root-stray").write_text("x")  # enclosing root is not part of the boundary
        code, g = self.audit()
        self.assertEqual(code, 0, g)
        self.assertTrue(g["gate2_clean_tree"]["passed"] and g["gate3_scope_isolation"]["passed"], g)
        self.assertTrue(g["gate4_commit_hygiene"]["passed"], g)

    def test_multi_repo_dirty_names_repo(self):
        self.multi_repo(dirty="b")
        code, g = self.audit()
        self.assertEqual(code, 1)
        self.assertIn("b/.worktrees/t", g["gate2_clean_tree"]["details"])
        self.assertNotIn("a/.worktrees/t", g["gate2_clean_tree"]["details"])

    def test_boundary_unknown_fails_closed(self):
        self.multi_repo()
        (self.repo / "AGENTS.md").write_text("| Repos / apps | `missing/` |\n")
        code, g = self.audit()
        self.assertEqual(code, 1)
        self.assertIn("boundary unknown", g["gate2_clean_tree"]["details"])

    def test_dirty_line_fixes(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from rotate_worker import task_exempt, resolve_task_boundary
        self.assertTrue(task_exempt("?? docs/task-plans/t/x.md", "t"))
        self.assertFalse(task_exempt("R  docs/task-plans/t/x.md -> src/x.md", "t"))  # rename out of the plan dir
        self.assertFalse(task_exempt("R  src/x.py -> docs/task-plans/t/x.py", "t"))  # rename into it
        self.assertTrue(task_exempt("R  docs/task-plans/t/a -> docs/task-plans/t/b", "t"))
        self.assertTrue(task_exempt(" M PROGRESS.md", None) and task_exempt(" M d/PROGRESS.md", None))
        self.assertFalse(task_exempt(" M MY_PROGRESS.md", None))
        (self.repo / "sub").mkdir()
        (self.repo / "AGENTS.md").write_text("  | Repos / apps | `sub` |\n")  # indented row still parsed
        roots, why = resolve_task_boundary(self.repo.resolve(), "t")
        self.assertEqual([l for _, l in roots], ["sub"], why)

    def test_persist_steering_twice(self):
        for text in ("first", "second"):
            res = cli("persist-steering", "t", "--text", text, "--target", str(self.repo), env=self.env)
            self.assertEqual(res.returncode, 0, res.stderr)
        d = self.repo / "docs/task-plans/t"
        ids = [json.loads(l)["id"] for l in (d / "steering.jsonl").read_text().splitlines()]
        self.assertEqual(ids, ["S-01", "S-02"])
        md = (d / "clarifications.md").read_text()
        self.assertEqual(md.count("## Steering Updates"), 1)
        under = md.split("## Steering Updates", 1)[1]
        self.assertTrue(under.index("[S-01]") < under.index("[S-02]"))
        self.assertIn("first", under)
        self.assertIn("second", under)


if __name__ == "__main__":
    unittest.main()
