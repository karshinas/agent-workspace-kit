#!/usr/bin/env python3
"""Tests for voice_prompt.py and voice_wrap.py."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import sys
sys.path.insert(0, str(Path(__file__).parent))

import voice_prompt
import voice_wrap


class TestVoicePrompt(unittest.TestCase):

    def test_system_prompt_present(self):
        self.assertIn("Technical Communication Coach", voice_prompt.SYSTEM_PROMPT)
        self.assertIn("vocabulary_upgrades", voice_prompt.SYSTEM_PROMPT)

    @patch("voice_prompt.subprocess.check_output")
    def test_call_agy_cli_parsing(self, mock_sub):
        mock_response = json.dumps({
            "elevated_prompt": "In backend/apps/company-service, enforce mutation idempotency and debounce button.",
            "vocabulary_upgrades": [
                {
                    "from": "make it not crash on double click",
                    "to": "enforce mutation idempotency with button debouncing",
                    "why": "Prevents race conditions and duplicate record generation on concurrent submissions."
                }
            ]
        })
        mock_sub.return_value = f"```json\n{mock_response}\n```"

        result = voice_prompt.call_agy_cli("make it not crash on double click")
        self.assertEqual(
            result["elevated_prompt"],
            "In backend/apps/company-service, enforce mutation idempotency and debounce button."
        )
        self.assertEqual(len(result["vocabulary_upgrades"]), 1)
        self.assertEqual(
            result["vocabulary_upgrades"][0]["to"],
            "enforce mutation idempotency with button debouncing"
        )

    def test_render_coaching_feedback(self):
        spoken = "table is slow and clicking twice breaks"
        elevated = "Optimize member table query to remediate N+1 bottleneck and enforce idempotency."
        upgrades = [{
            "from": "table is slow",
            "to": "remediate N+1 bottleneck",
            "why": "Eliminates sequential roundtrip queries."
        }]
        voice_prompt.render_coaching_feedback(spoken, elevated, upgrades)

    def test_transcribe_audio_empty_or_nonexistent(self):
        self.assertEqual(voice_prompt.transcribe_audio("/nonexistent/path.wav"), "")

        with tempfile.NamedTemporaryFile(suffix=".wav") as f:
            f.write(b"RIFFtiny")
            f.flush()
            self.assertEqual(voice_prompt.transcribe_audio(f.name), "")

    @patch("speech_recognition.Recognizer.record")
    @patch("speech_recognition.Recognizer.recognize_google")
    @patch("speech_recognition.AudioFile")
    def test_transcribe_audio_timeout(self, mock_audio, mock_recognize, mock_record):
        # Create a mock valid wav file (> 2000 bytes)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(b"RIFF" + b"\x00" * 3000)
            temp_path = f.name

        try:
            mock_recognize.side_effect = Exception("Timeout or connection error")
            res = voice_prompt.transcribe_audio(temp_path, timeout=0.1)
            self.assertEqual(res, "")
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)


class TestVoiceWrap(unittest.TestCase):

    def test_bracketed_paste_wrapping(self):
        text = "git checkout -b feat/new-work"
        wrapped = voice_wrap.wrap_bracketed_paste(text)
        self.assertTrue(wrapped.startswith(b"\x1b[200~"))
        self.assertTrue(wrapped.endswith(b"\x1b[201~"))
        self.assertEqual(wrapped, b"\x1b[200~git checkout -b feat/new-work\x1b[201~")

    def test_get_erase_sequence(self):
        badge = "[🎙️ recording...]"
        erase = voice_wrap.get_erase_sequence(badge)
        expected_len = len(badge) * 3  # \x08 + space + \x08
        self.assertEqual(len(erase), expected_len)
        self.assertTrue(erase.startswith(b"\x08 \x08"))

    @patch.dict(os.environ, {"HERDR_TERMINAL": "t117"})
    def test_detect_herdr_terminal_env(self):
        ctx = voice_wrap.detect_herdr_terminal()
        self.assertEqual(ctx.address, "t117")

    @patch("voice_wrap.subprocess.Popen")
    @patch("voice_wrap.shutil.which", return_value="/bin/hc")
    def test_set_herdr_label(self, mock_which, mock_popen):
        ctx = voice_wrap.HerdrContext("t115", "fcm / 1")
        voice_wrap.set_herdr_label("🎙️ Recording...", terminal=ctx)
        mock_popen.assert_called_once()
        cmd = mock_popen.call_args[0][0]
        self.assertEqual(cmd, ["hc", "label", "t115", "voice=🎙️ Recording...", "where=🎙️ Recording... · fcm / 1"])

        mock_popen.reset_mock()
        voice_wrap.set_herdr_label(None, terminal=ctx)
        mock_popen.assert_called_once()
        cmd = mock_popen.call_args[0][0]
        self.assertEqual(cmd, ["hc", "label", "t115", "voice=", "where=fcm / 1"])

    @patch("voice_wrap.subprocess.Popen")
    @patch("voice_wrap.shutil.which", return_value="/bin/notify-send")
    def test_send_desktop_notification(self, mock_which, mock_popen):
        voice_wrap.send_desktop_notification("Title", "Body", expire_ms=1000)
        mock_popen.assert_called_once()
        cmd = mock_popen.call_args[0][0]
        self.assertIn("notify-send", cmd)
        self.assertIn("Title", cmd)
        self.assertIn("Body", cmd)


if __name__ == "__main__":
    unittest.main()
