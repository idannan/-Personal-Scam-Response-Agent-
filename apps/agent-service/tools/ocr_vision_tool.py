"""Gemini Flash Vision OCR tool for PULIH evidence (TASK-204).

The public contract follows specs/03-SDD.md section 5.1: a LangChain
``@tool`` named ``ocr_vision_tool(image_path: str) -> dict``. The SDK itself
is the current ``google-genai`` package because the legacy
``google-generativeai`` SDK used in the SDD snippet reached end-of-life in
November 2025 and ``gemini-1.5-flash`` is retired.

No real API call happens in the unit suite: tests patch
:func:`_generate_response`, the single boundary that talks to Gemini.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from PIL import Image

from models.state import ExtractedEntities

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
_DEFAULT_MODEL = "gemini-3.8-flash"
_DEFAULT_TIMEOUT_SECONDS = 8.0
_DEFAULT_MAX_ATTEMPTS = 3  # GEMINI_MAX_RETRIES counts total attempts.
_BACKOFF_SECONDS = (0.5, 1.0)
_MAX_ERROR_LENGTH = 300

_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.IGNORECASE | re.DOTALL)

PROMPT = """Analisis gambar ini secara teliti. Ekstrak teks utuh dan kelompokkan entitas teknis berikut dalam format JSON:
- bank_accounts: daftar nomor rekening
- phone_numbers: daftar nomor HP/WhatsApp
- urls: daftar link/URL
- names: daftar nama pemilik rekening, kontak, atau nama bank yang disebut
- extracted_text: isi teks utuh

Kembalikan hanya objek JSON dengan kelima kunci tersebut."""


class OCRResponse(BaseModel):
    """Structured output contract sent to Gemini as a JSON schema."""

    bank_accounts: list[str] = Field(default_factory=list)
    phone_numbers: list[str] = Field(default_factory=list)
    urls: list[str] = Field(default_factory=list)
    names: list[str] = Field(default_factory=list)
    extracted_text: str = ""


def prepare_image(image_path: str) -> str:
    """Redaction seam for TASK-401; currently a no-op."""
    return image_path


def _positive_float(value: str | None, default: float) -> float:
    try:
        parsed = float(value) if value is not None else default
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _positive_int(value: str | None, default: int) -> int:
    try:
        parsed = int(value) if value is not None else default
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _settings() -> tuple[str, str, float, int]:
    load_dotenv(_ENV_PATH)
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    model = (os.getenv("GEMINI_MODEL") or "").strip() or _DEFAULT_MODEL
    timeout = _positive_float(
        os.getenv("GEMINI_TIMEOUT_SECONDS"), _DEFAULT_TIMEOUT_SECONDS
    )
    attempts = _positive_int(os.getenv("GEMINI_MAX_RETRIES"), _DEFAULT_MAX_ATTEMPTS)
    return api_key, model, timeout, attempts


def _load_image(image_path: str) -> tuple[bytes, str]:
    path = Path(image_path)
    with Image.open(path) as image:
        image_format = image.format or "PNG"
        image.verify()
    mime_type = Image.MIME.get(image_format, "image/png")
    return path.read_bytes(), mime_type


def _generate_response(
    api_key: str,
    model: str,
    timeout: float,
    prompt: str,
    image_bytes: bytes,
    mime_type: str,
) -> str:
    """Single Gemini boundary; patched by tests to keep them offline."""
    with genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout),
    ) as client:
        response = client.models.generate_content(
            model=model,
            contents=[
                prompt,
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            ],
            config=types.GenerateContentConfig(
                temperature=0,
                max_output_tokens=2048,
                response_mime_type="application/json",
                response_json_schema=OCRResponse.model_json_schema(),
            ),
        )
    return response.text or ""


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = _FENCE_RE.sub(r"\1", text.strip()) if _FENCE_RE.match(text.strip()) else text.strip()
    start = cleaned.find("{")
    if start == -1:
        raise ValueError("Gemini response does not contain a JSON object")
    try:
        payload, _ = json.JSONDecoder().raw_decode(cleaned[start:])
    except json.JSONDecodeError:
        end = cleaned.rfind("}")
        if end <= start:
            raise
        payload = json.loads(cleaned[start : end + 1])
    if not isinstance(payload, dict):
        raise ValueError("Gemini response JSON is not an object")
    return payload


def _dedupe(values: list[str]) -> list[str]:
    cleaned = (str(value).strip() for value in values if str(value).strip())
    return list(dict.fromkeys(cleaned))


def _success_result(payload: OCRResponse) -> dict[str, Any]:
    entities = ExtractedEntities(
        bank_accounts=_dedupe(payload.bank_accounts),
        phone_numbers=_dedupe(payload.phone_numbers),
        urls=_dedupe(payload.urls),
        names=_dedupe(payload.names),
        raw_text=payload.extracted_text.strip(),
    )
    return {
        "bank_accounts": entities.bank_accounts,
        "phone_numbers": entities.phone_numbers,
        "urls": entities.urls,
        "names": entities.names,
        "extracted_text": entities.raw_text,
    }


def _error_result(exc: Exception) -> dict[str, Any]:
    reason = f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else 'unknown'}"
    return {
        "error": f"OCR execution failed: {reason[:_MAX_ERROR_LENGTH]}",
        "bank_accounts": [],
        "phone_numbers": [],
        "urls": [],
        "names": [],
        "extracted_text": "",
    }


def _run_ocr(image_path: str) -> dict[str, Any]:
    api_key, model, timeout, attempts = _settings()
    if not api_key:
        return _error_result(ValueError("GEMINI_API_KEY is not set"))

    try:
        image_bytes, mime_type = _load_image(prepare_image(image_path))
    except Exception as exc:  # noqa: BLE001 - tool must degrade, never raise
        return _error_result(exc)

    last_error: Exception = ValueError("OCR did not run")
    for attempt in range(1, attempts + 1):
        try:
            raw = _generate_response(
                api_key, model, timeout, PROMPT, image_bytes, mime_type
            )
            payload = OCRResponse.model_validate(_extract_json_object(raw))
            return _success_result(payload)
        except Exception as exc:  # noqa: BLE001 - retry then degrade
            last_error = exc
            if attempt < attempts:
                time.sleep(_BACKOFF_SECONDS[attempt - 1])

    return _error_result(last_error)


@tool
def ocr_vision_tool(image_path: str) -> dict:
    """Mengekstrak teks dan entitas (rekening, nama, HP, URL) dari gambar bukti."""
    return _run_ocr(image_path)
