"""Manual live smoke test for the Gemini OCR tool (not part of unittest).

Run only when you explicitly want to spend a real API call:

    PULIH_LIVE_GEMINI=1 .venv/bin/python scripts/smoke_ocr.py

The script creates a synthetic image, so no real PII is sent to Gemini.
It prints only key names/counts, never the API key or raw extracted text.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.ocr_vision_tool import ocr_vision_tool  # noqa: E402


def main() -> int:
    if os.getenv("PULIH_LIVE_GEMINI") != "1":
        print("Set PULIH_LIVE_GEMINI=1 to run the live OCR smoke test.")
        return 0

    load_dotenv(ROOT / ".env")
    if not (os.getenv("GEMINI_API_KEY") or "").strip():
        print("GEMINI_API_KEY is empty; fill the local .env first.")
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        image_path = Path(tmp) / "synthetic-bukti.png"
        image = Image.new("RGB", (640, 220), "white")
        draw = ImageDraw.Draw(image)
        draw.text((12, 12), "BCA 1234567890", fill="black")
        draw.text((12, 44), "081234567890", fill="black")
        draw.text((12, 76), "https://scam.example", fill="black")
        draw.text((12, 108), "Nama: Budi", fill="black")
        image.save(image_path)

        result = ocr_vision_tool.invoke({"image_path": str(image_path)})

    summary = {
        key: (len(value) if isinstance(value, list) else bool(value))
        for key, value in result.items()
    }
    print(f"model={os.getenv('GEMINI_MODEL', 'gemini-3.8-flash')}")
    print(summary)
    return 0 if "error" not in result else 1


if __name__ == "__main__":
    raise SystemExit(main())
