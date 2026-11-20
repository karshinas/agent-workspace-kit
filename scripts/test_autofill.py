#!/usr/bin/env python3
"""Tests for core/voice/autofill.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "core" / "voice" / "autofill.py"


_TMP = tempfile.TemporaryDirectory()  # empty cwd so file resolution never adds a block
EMPTY = _TMP.name


def run(text, cwd=None, voice_dir=None, stdin=None):
    env = {k: v for k, v in os.environ.items() if k != "AI_VOICE_DIR"}
    if voice_dir:
        env["AI_VOICE_DIR"] = str(voice_dir)
    cmd = [sys.executable, str(SCRIPT)] + ([text] if text is not None else [])
    return subprocess.run(cmd, cwd=cwd or EMPTY, env=env, input=stdin,
                          capture_output=True, text=True)


class TestAutofill(unittest.TestCase):
    def out(self, text, **kw):
        r = run(text, **kw)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_phonetic_fix(self):
        self.assertEqual(self.out("run pie test now"), "run pytest now")

    def test_longest_phrase_first(self):
        self.assertEqual(self.out("use next js"), "use Next.js")

    def test_acronym(self):
        self.assertEqual(self.out("call the api and parse json"), "call the API and parse JSON")

    def test_filler_stripping_and_spaces(self):
        self.assertEqual(self.out("uh run   the um tests"), "run the tests")

    def test_backticks_untouched(self):
        self.assertEqual(self.out("fix `uh the api` api"), "fix `uh the api` API")

    def test_path_url_guard(self):
        for s in ("edit settings.json", "open ~/.codex/config.toml", "visit github.com",
                  "run with --json output", "check the api-gateway.ts file"):
            self.assertEqual(self.out(s), s)

    def test_shorthand_whole_utterance_only(self):
        self.assertEqual(self.out("Show status."), "git status")
        self.assertEqual(self.out("please show status of the build"), "please show status of the build")

    def test_missing_vocab_passthrough(self):
        with tempfile.TemporaryDirectory() as d:
            r = run("uh pie test", voice_dir=d)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "uh pie test"))
            self.assertIn("autofill", r.stderr)

    def test_invalid_vocab_passthrough(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "vocabulary.json").write_text("{nope")
            r = run("uh pie test", voice_dir=d)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "uh pie test"))
            self.assertIn("autofill", r.stderr)

    def test_stdin_input(self):
        r = run(None, stdin="um pie test\n")
        self.assertEqual(r.stdout.strip(), "pytest")

    def test_non_repo_resolves_files(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "sub").mkdir()
            Path(d, "sub", "voice_wrap.py").write_text("")
            Path(d, "node_modules").mkdir()
            Path(d, "node_modules", "voice_wrap.js").write_text("")
            out = self.out("open voice wrap", cwd=d)
            self.assertIn("[Resolved Context]\n- sub/voice_wrap.py (", out)
            self.assertNotIn("node_modules", out)

    def test_no_match_no_block(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "alpha.txt").write_text("")
            self.assertNotIn("[Resolved Context]", self.out("zzzqqq wwwxxx", cwd=d))

    def test_no_resolve_for_paths_or_shorthand(self):
        self.assertNotIn("[Resolved Context]", self.out("open ~/.codex/config.toml", cwd=ROOT))
        self.assertNotIn("[Resolved Context]", self.out("run the checks", cwd=ROOT))

    def test_matched_words_shown(self):
        self.assertIn('scripts/voice_prompt.py (1.00 · "voice prompt")', self.out("the voice prompt", cwd=ROOT))

    def test_phonetic_before_filler(self):
        self.assertEqual(self.out("start the dock er container"), "start the Docker container")

    def test_bad_schema_never_crashes(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "vocabulary.json").write_text(json.dumps({"phonetic_fixes": ["x"]}))
            r = run("uh pie test", voice_dir=d)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "uh pie test"))
            self.assertIn("autofill", r.stderr)

    def test_backtick_whitespace_and_commas_untouched(self):
        self.assertEqual(self.out("run `a  b` and `f(x,,y)` now"), "run `a  b` and `f(x,,y)` now")

    def test_orphan_commas_collapsed(self):
        self.assertEqual(self.out("so, uh, run it"), "so, run it")

    def test_empty_vocab_still_resolves(self):
        with tempfile.TemporaryDirectory() as v, tempfile.TemporaryDirectory() as d:
            Path(v, "vocabulary.json").write_text("{}")
            Path(d, "voice_wrap.py").write_text("")
            self.assertIn("voice_wrap.py", self.out("open voice wrap", cwd=d, voice_dir=v))

    def test_depth_limit(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a/b/c").mkdir(parents=True)
            Path(d, "a/b/c/d").mkdir()
            Path(d, "a/b/c/shallowfile.py").write_text("")
            Path(d, "a/b/c/d/deepfile.py").write_text("")
            out = self.out("open shallowfile and deepfile", cwd=d)
            self.assertIn("shallowfile.py", out)
            self.assertNotIn("deepfile.py", out)

    def test_ac1(self):
        out = self.out("uh run the boot strap test with pie test", cwd=ROOT)
        self.assertIn("pytest", out)
        self.assertIn("scripts/test_bootstrap.py", out)


if __name__ == "__main__":
    unittest.main()
