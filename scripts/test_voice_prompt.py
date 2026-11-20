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


if __name__ == "__main__":
    unittest.main()
