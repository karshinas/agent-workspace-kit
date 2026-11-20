import os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "core/voice"
INSTALL = SRC / "install.py"
ORIG = "# my gemini\nline two, no trailing newline"
B, E = "<!-- ai-voice:begin -->", "<!-- ai-voice:end -->"


def run(home, src=INSTALL, check=True):
    env = {**os.environ, "HOME": str(home)}
    r = subprocess.run([sys.executable, str(src)], env=env, capture_output=True, text=True)
    if check:
        assert r.returncode == 0, r.stdout + r.stderr
    return r


def home_with(t, *roots):
    h = Path(t)
    for r in roots or (".claude", ".gemini/config", ".codex"):
        (h / r).mkdir(parents=True, exist_ok=True)
    return h


class InstallTest(unittest.TestCase):
    def test_install_idempotent(self):
        with tempfile.TemporaryDirectory() as t:
            h = home_with(t)
            g = h / ".gemini/config/GEMINI.md"
            g.write_bytes(ORIG.encode())
            run(h)
            self.assertTrue(g.read_text().startswith(ORIG))
            self.assertIn(f"@{h}/.ai-voice/RULES.md", g.read_text())
            rules = (SRC / "RULES.md").read_text().rstrip("\n")
            self.assertIn(rules, (h / ".codex/AGENTS.md").read_text())
            self.assertIn("@~/.ai-voice/RULES.md", (h / ".claude/CLAUDE.md").read_text())
            for d in (".claude", ".gemini/config", ".codex"):
                self.assertTrue((h / d / "skills/v/SKILL.md").exists())
            for s in ("autofill.py", "hud.py"):
                self.assertTrue(os.access(h / ".ai-voice" / s, os.X_OK), s)
            backups = sorted((h / ".ai-voice/backups").iterdir())
            self.assertEqual((backups[0] / ".gemini/config/GEMINI.md").read_bytes(), ORIG.encode())
            out = run(h).stdout
            self.assertTrue(all(l.startswith("unchanged") for l in out.splitlines()), out)
            self.assertEqual(sorted((h / ".ai-voice/backups").iterdir()), backups)
            self.assertFalse((h / ".claude/settings.json").exists())

    def test_replace_keeps_user_text_and_single_block(self):
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as s:
            h = home_with(t)
            src = Path(s) / "voice"
            subprocess.run(["cp", "-r", str(SRC), str(src)], check=True)
            a = h / ".codex/AGENTS.md"
            a.write_text(f"mine\n\n{B}\nold\n{E}\ntail\n")
            run(h, src / "install.py")
            (src / "RULES.md").write_text("# changed rules\n")
            run(h, src / "install.py")
            txt = a.read_text()
            self.assertEqual((txt.count(B), txt.count(E)), (1, 1))
            self.assertIn("# changed rules", txt)
            self.assertTrue(txt.startswith("mine\n") and txt.endswith("tail\n"))
            self.assertNotIn("old\n", txt)

    def test_backup_never_overwritten(self):
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as s:
            h = home_with(t)
            src = Path(s) / "voice"
            subprocess.run(["cp", "-r", str(SRC), str(src)], check=True)
            a = h / ".codex/AGENTS.md"
            a.write_text("original\n")
            run(h, src / "install.py")
            (src / "RULES.md").write_text("# changed rules\n")
            run(h, src / "install.py")
            # a second-boundary straddle makes a 2nd dir; only the oldest must hold the original
            bks = sorted((h / ".ai-voice/backups").glob("*/.codex/AGENTS.md"))
            self.assertEqual(bks[0].read_text(), "original\n")

    def test_malformed_block_errors_and_leaves_file(self):
        with tempfile.TemporaryDirectory() as t:
            h = home_with(t)
            c = h / ".claude/CLAUDE.md"
            for bad in (f"{E}\nx\n{B}\n", f"{B}\na\n{E}\n{B}\nb\n{E}\n", f"{B}\nno end\n"):
                c.write_text(bad)
                r = run(h, check=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f"error {c}: malformed ai-voice block", r.stdout)
                self.assertEqual(c.read_text(), bad)

    def test_skips_missing_engines(self):
        with tempfile.TemporaryDirectory() as t:
            h = home_with(t, ".claude")
            out = run(h).stdout
            self.assertIn("skipped gemini (not installed)", out)
            self.assertIn("skipped codex (not installed)", out)
            self.assertFalse((h / ".gemini").exists() or (h / ".codex").exists())
            self.assertTrue((h / ".claude/skills/v/SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
