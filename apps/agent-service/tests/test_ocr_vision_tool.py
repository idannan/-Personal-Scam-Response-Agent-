"""TASK-204: Gemini Flash Vision OCR tool (offline, all API calls mocked)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools.ocr_vision_tool import PROMPT, ocr_vision_tool

SETTINGS = ("test-key", "gemini-3.8-flash", 8.0, 3)


def payload(**overrides) -> str:
    values = {
        "bank_accounts": ["1234567890"],
        "phone_numbers": ["081234567890"],
        "urls": ["https://scam.example"],
        "names": ["Budi", "BCA"],
        "extracted_text": "Transfer ke BCA 1234567890",
    }
    values.update(overrides)
    return json.dumps(values)


class OCRVisionToolTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.image_path = str(Path(self.tmp.name) / "bukti.png")
        Image.new("RGB", (48, 32), "white").save(self.image_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def invoke(self) -> dict:
        return ocr_vision_tool.invoke({"image_path": self.image_path})

    @patch("tools.ocr_vision_tool._settings", return_value=SETTINGS)
    def test_extracts_all_entities_and_full_text(self, _settings) -> None:
        with patch(
            "tools.ocr_vision_tool._generate_response", return_value=payload()
        ) as generate:
            result = self.invoke()

        self.assertEqual(result["bank_accounts"], ["1234567890"])
        self.assertEqual(result["phone_numbers"], ["081234567890"])
        self.assertEqual(result["urls"], ["https://scam.example"])
        self.assertEqual(result["names"], ["Budi", "BCA"])
        self.assertEqual(result["extracted_text"], "Transfer ke BCA 1234567890")
        self.assertNotIn("error", result)

        args = generate.call_args.args
        self.assertEqual(args[1], "gemini-3.8-flash")
        self.assertEqual(args[2], 8.0)
        self.assertEqual(args[3], PROMPT)
        self.assertIn("names", args[3])
        self.assertEqual(args[5], "image/png")

    @patch("tools.ocr_vision_tool._settings", return_value=SETTINGS)
    def test_accepts_json_fence_and_trailing_text(self, _settings) -> None:
        fenced = f"```json\n{payload(names=['Andi'])}\n```\nSemua entitas ditemukan."
        with patch("tools.ocr_vision_tool._generate_response", return_value=fenced):
            result = self.invoke()
        self.assertEqual(result["names"], ["Andi"])
        self.assertEqual(result["urls"], ["https://scam.example"])

    @patch("tools.ocr_vision_tool._settings", return_value=SETTINGS)
    def test_invalid_llm_payload_degrades_to_error_result(self, _settings) -> None:
        bad = payload(bank_accounts="1234567890")
        with patch("tools.ocr_vision_tool._generate_response", return_value=bad):
            result = self.invoke()
        self.assertIn("OCR execution failed", result["error"])
        self.assertEqual(result["bank_accounts"], [])
        self.assertEqual(result["names"], [])
        self.assertEqual(result["extracted_text"], "")

    @patch("tools.ocr_vision_tool._settings", return_value=("", *SETTINGS[1:]))
    def test_missing_api_key_short_circuits(self, _settings) -> None:
        with patch("tools.ocr_vision_tool._generate_response") as generate:
            result = self.invoke()
        generate.assert_not_called()
        self.assertIn("GEMINI_API_KEY", result["error"])

    @patch("tools.ocr_vision_tool._settings", return_value=SETTINGS)
    def test_retries_three_attempts_with_exponential_backoff(self, _settings) -> None:
        with patch(
            "tools.ocr_vision_tool._generate_response",
            side_effect=RuntimeError("upstream timeout"),
        ) as generate, patch("tools.ocr_vision_tool.time.sleep") as sleep:
            result = self.invoke()

        self.assertEqual(generate.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0.5, 1.0])
        self.assertIn("OCR execution failed", result["error"])
        self.assertIn("upstream timeout", result["error"])

    @patch("tools.ocr_vision_tool._settings", return_value=SETTINGS)
    def test_unreadable_image_skips_api_call(self, _settings) -> None:
        with patch("tools.ocr_vision_tool._generate_response") as generate:
            result = ocr_vision_tool.invoke({"image_path": "/nonexistent/bukti.png"})
        generate.assert_not_called()
        self.assertIn("OCR execution failed", result["error"])

    @patch("tools.ocr_vision_tool._settings", return_value=SETTINGS)
    def test_prepare_image_hook_is_used(self, _settings) -> None:
        with patch(
            "tools.ocr_vision_tool.prepare_image", return_value=self.image_path
        ) as prepare, patch(
            "tools.ocr_vision_tool._generate_response", return_value=payload()
        ):
            self.invoke()
        prepare.assert_called_once_with(self.image_path)


if __name__ == "__main__":
    unittest.main()
