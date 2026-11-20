#!/usr/bin/env python3
"""Tests for voice_prompt.py."""

import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import sys
sys.path.insert(0, str(Path(__file__).parent))

import voice_prompt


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
        # Should execute without errors
        spoken = "table is slow and clicking twice breaks"
        elevated = "Optimize member table query to remediate N+1 bottleneck and enforce idempotency."
        upgrades = [{
            "from": "table is slow",
            "to": "remediate N+1 bottleneck",
            "why": "Eliminates sequential roundtrip queries."
        }]
        voice_prompt.render_coaching_feedback(spoken, elevated, upgrades)

    def test_transcribe_audio_missing_file(self):
        result = voice_prompt.transcribe_audio("/nonexistent/file.wav")
        self.assertEqual(result, "")

    @patch("voice_wrap.subprocess.Popen")
    @patch("voice_wrap.shutil.which")
    def test_herdr_label_and_notification(self, mock_which, mock_popen):
        import voice_wrap
        mock_which.return_value = "/usr/bin/hc"

        # Setting label
        voice_wrap.set_herdr_label("🎙️ Recording...")
        mock_popen.assert_called_with(
            ["hc", "label", "voice=🎙️ Recording..."],
            stdout=voice_wrap.subprocess.DEVNULL,
            stderr=voice_wrap.subprocess.DEVNULL,
        )

        # Clearing label
        voice_wrap.set_herdr_label(None)
        mock_popen.assert_called_with(
            ["hc", "label", "voice="],
            stdout=voice_wrap.subprocess.DEVNULL,
            stderr=voice_wrap.subprocess.DEVNULL,
        )

        # Notification
        mock_which.return_value = "/usr/bin/notify-send"
        voice_wrap.send_desktop_notification("Test Title", "Test Body", 1200)
        mock_popen.assert_called_with(
            [
                "notify-send",
                "-t", "1200",
                "-a", "Herdr Voice Coach",
                "-h", "string:synchronous:voice-coach",
                "Test Title",
                "Test Body",
            ],
            stdout=voice_wrap.subprocess.DEVNULL,
            stderr=voice_wrap.subprocess.DEVNULL,
        )

    @patch("voice_wrap.os.write")
    def test_bracketed_paste_injection(self, mock_write):
        import voice_wrap
        voice_wrap.inject_prompt_to_pty(10, "Hello agent")
        expected_bytes = b"\x1b[200~Hello agent\x1b[201~"
        mock_write.assert_called_with(10, expected_bytes)


if __name__ == "__main__":
    unittest.main()
