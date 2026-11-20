#!/usr/bin/env python3
"""Tests for core/voice/hud.py."""
import json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUD = ROOT / "core/voice/hud.py"
FIX = ROOT / "scripts/fixtures/hud"
ANSI = re.compile(r"\033\[[0-9;]*m")


def run(engine, stdin, cfg=None):
    env = {**os.environ, "CLAUDE_CONFIG_DIR": cfg or tempfile.mkdtemp()}
    p = subprocess.run([sys.executable, str(HUD), "--engine", engine], input=stdin,
                       capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stderr
    return p.stdout


class TestHud(unittest.TestCase):
    def lines(self, out):
        ls = out.rstrip("\n").split("\n")
        self.assertEqual(len(ls), 2, out)
        return [ANSI.sub("", l) for l in ls]

    def test_fixtures(self):
        for e in ("claude", "agy"):
            l1, l2 = self.lines(run(e, (FIX / f"{e}.json").read_text()))
            self.assertIn("agent-workspace-kit-voice", l1)
            self.assertTrue(l2.startswith("CTX "), l2)
        self.assertIn("Opus 5.5", self.lines(run("claude", (FIX / "claude.json").read_text()))[0])
        self.assertIn("17%", self.lines(run("agy", (FIX / "agy.json").read_text()))[1])  # 5H used

    def test_empty_and_garbage(self):
        for s in ("{}", "not json", "", "[1,2]", "null"):
            l1, l2 = self.lines(run("claude", s))
            self.assertIn("--", l2)

    def test_clamping(self):
        l2 = self.lines(run("claude", json.dumps({"context_window": {"used_percentage": -5},
             "rate_limits": {"five_hour": {"used_percentage": 140}}})))[1]
        self.assertIn("CTX ▱▱▱▱▱▱▱▱▱▱ 0%", l2)
        self.assertIn("5H ▰▰▰▰▰▰▰▰▰▰ 100%", l2)

    def test_newline_and_esc_in_model(self):
        l1 = self.lines(run("claude", json.dumps({"model": {"display_name": "a\nb\x1b[31m"}})))[0]
        self.assertTrue(l1.startswith("a b"), l1)

    def test_infinity_keeps_other_fields(self):
        l2 = self.lines(run("claude", '{"context_window":{"used_percentage":Infinity},"rate_limits":{"five_hour":{"used_percentage":50}}}'))[1]
        self.assertIn("5H ▰▰▰▰▰▱▱▱▱▱ 50%", l2)

    def test_bad_engine_still_two_lines(self):
        p = subprocess.run([sys.executable, str(HUD), "--engine", "bogus"], input="{}", capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(len(p.stdout.rstrip("\n").split("\n")), 2)

    def test_colours(self):
        out = run("claude", json.dumps({"context_window": {"used_percentage": 90}}))
        self.assertIn("\033[31m", out)

    def test_badge(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertNotIn("PONYTAIL", run("claude", "{}", d))
            Path(d, ".ponytail-active").write_text("full\n")
            self.assertIn("[PONYTAIL]", run("claude", "{}", d))
            Path(d, ".ponytail-active").write_text("ultra\n")
            self.assertIn("[PONYTAIL:ULTRA]", run("claude", "{}", d))
            self.assertNotIn("PONYTAIL", run("agy", "{}", d))


if __name__ == "__main__":
    unittest.main()
