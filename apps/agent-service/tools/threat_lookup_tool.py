"""External threat lookup tool for PULIH verification (TASK-206).

Contract: specs/03-SDD.md section 5.2 ``threat_lookup_tool(entity_type,
entity_value)``. URLs are checked against the Google Safe Browsing Lookup API
(v4); bank accounts and phone numbers are checked against the internal
``blacklist_entries`` table through ``DATABASE_URL``.

Both external boundaries are isolated in ``_safe_browsing_lookup`` and
``_query_blacklist_db`` so the unit suite stays offline. Any failure degrades
to an ``Unverified`` result instead of raising (PRD:236).
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool
from psycopg import Connection
from psycopg.rows import dict_row

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
_SAFE_BROWSING_URL = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
_CLIENT_ID = "pulih"
_CLIENT_VERSION = "1.0"
_THREAT_TYPES = ("MALWARE", "SOCIAL_ENGINEERING")
_PLATFORM_TYPES = ("ANY_PLATFORM",)
_THREAT_ENTRY_TYPES = ("URL",)
_DEFAULT_TIMEOUT_SECONDS = 8.0
_DEFAULT_MAX_ATTEMPTS = 3  # SAFE_BROWSING_MAX_RETRIES counts total attempts.
_BACKOFF_SECONDS = (0.5, 1.0)
_MAX_ERROR_LENGTH = 300

_ENTITY_ALIASES = {
    "url": "url",
    "link": "url",
    "bank_account": "bank_account",
    "account": "bank_account",
    "rekening": "bank_account",
    "phone": "phone",
    "phone_number": "phone",
    "hp": "phone",
}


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


def _safe_browsing_settings() -> tuple[str, float, int]:
    load_dotenv(_ENV_PATH)
    api_key = (os.getenv("GOOGLE_SAFE_BROWSING_API_KEY") or "").strip()
    timeout = _positive_float(
        os.getenv("SAFE_BROWSING_TIMEOUT_SECONDS"), _DEFAULT_TIMEOUT_SECONDS
    )
    attempts = _positive_int(
        os.getenv("SAFE_BROWSING_MAX_RETRIES"), _DEFAULT_MAX_ATTEMPTS
    )
    return api_key, timeout, attempts


def _database_url() -> str:
    load_dotenv(_ENV_PATH)
    return (os.getenv("DATABASE_URL") or "").strip()


def _normalize_entity(entity_type: str, value: str) -> str:
    cleaned = str(value).strip()
    if entity_type in ("bank_account", "phone"):
        digits = re.sub(r"\D", "", cleaned)
        if entity_type == "phone" and digits.startswith("62") and len(digits) > 9:
            digits = f"0{digits[2:]}"
        return digits
    return cleaned


def _reason(exc: Exception) -> str:
    first_line = str(exc).splitlines()[0] if str(exc) else "unknown"
    return f"{type(exc).__name__}: {first_line}"[:_MAX_ERROR_LENGTH]


def _result(
    entity: str,
    source: str,
    is_blacklisted: bool,
    threat_score: float,
    category: str,
    report_count: int,
    error: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "entity": entity,
        "source": source,
        "is_blacklisted": bool(is_blacklisted),
        "threat_score": float(threat_score),
        "category": category,
        "report_count": int(report_count),
    }
    if error:
        result["error"] = error
    return result


def _degraded_result(entity: str, source: str, exc: Exception) -> dict[str, Any]:
    return _result(
        entity,
        source,
        False,
        0.0,
        "Unverified",
        0,
        error=f"Threat lookup failed: {_reason(exc)}",
    )


def _safe_browsing_lookup(url: str, api_key: str, timeout: float) -> dict[str, Any]:
    """Single HTTP boundary; patched by tests to keep them offline."""
    response = requests.post(
        _SAFE_BROWSING_URL,
        params={"key": api_key},
        json={
            "client": {"clientId": _CLIENT_ID, "clientVersion": _CLIENT_VERSION},
            "threatInfo": {
                "threatTypes": list(_THREAT_TYPES),
                "platformTypes": list(_PLATFORM_TYPES),
                "threatEntryTypes": list(_THREAT_ENTRY_TYPES),
                "threatEntries": [{"url": url}],
            },
        },
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    return payload if isinstance(payload, dict) else {}


def _url_result(entity: str, payload: dict[str, Any]) -> dict[str, Any]:
    matches = payload.get("matches") or []
    if not isinstance(matches, list):
        matches = []
    matched = any(
        str(match.get("threat", {}).get("url", "")).rstrip("/") == entity.rstrip("/")
        for match in matches
        if isinstance(match, dict)
    )
    if matched:
        return _result(entity, "safe_browsing", True, 0.95, "Phishing Link", 0)
    return _result(entity, "safe_browsing", False, 0.05, "Clean", 0)


def _query_blacklist_db(
    entity_type: str, value: str, dsn: str
) -> dict[str, Any] | None:
    """Single database boundary; patched by tests to keep them offline."""
    with Connection.connect(
        dsn,
        autocommit=True,
        row_factory=dict_row,
    ) as connection:
        row = connection.execute(
            "SELECT scam_category, report_count FROM blacklist_entries "
            "WHERE entity_type = %s AND entity_value = %s LIMIT 1",
            (entity_type, value),
        ).fetchone()
    return dict(row) if row else None


def _account_result(entity_type: str, entity: str) -> dict[str, Any]:
    dsn = _database_url()
    if not dsn:
        return _degraded_result(entity, "blacklist_db", ValueError("DATABASE_URL is not set"))
    try:
        record = _query_blacklist_db(entity_type, entity, dsn)
    except Exception as exc:  # noqa: BLE001 - missing table/DB degrades safely
        return _degraded_result(entity, "blacklist_db", exc)

    if record:
        category = str(record.get("scam_category") or "Scam")
        report_count = int(record.get("report_count") or 1)
        return _result(entity, "blacklist_db", True, 1.0, category, report_count)
    return _result(entity, "blacklist_db", False, 0.0, "Unreported", 0)


def _run_lookup(entity_type: str, entity_value: str) -> dict[str, Any]:
    normalized_type = _ENTITY_ALIASES.get(str(entity_type).strip().lower())
    if normalized_type is None:
        return _result(
            str(entity_value).strip(),
            "unknown",
            False,
            0.0,
            "Unverified",
            0,
            error=f"Threat lookup failed: unsupported entity_type {entity_type!r}",
        )

    entity = _normalize_entity(normalized_type, entity_value)
    if not entity:
        return _result(
            "",
            "unknown",
            False,
            0.0,
            "Unverified",
            0,
            error="Threat lookup failed: empty entity_value",
        )

    if normalized_type == "url":
        api_key, timeout, attempts = _safe_browsing_settings()
        if not api_key:
            return _degraded_result(
                entity, "safe_browsing", ValueError("GOOGLE_SAFE_BROWSING_API_KEY is not set")
            )
        last_error: Exception = ValueError("Safe Browsing did not run")
        for attempt in range(1, attempts + 1):
            try:
                return _url_result(entity, _safe_browsing_lookup(entity, api_key, timeout))
            except Exception as exc:  # noqa: BLE001 - retry then degrade
                last_error = exc
                if attempt < attempts:
                    time.sleep(_BACKOFF_SECONDS[attempt - 1])
        return _degraded_result(entity, "safe_browsing", last_error)

    return _account_result(normalized_type, entity)


@tool
def threat_lookup_tool(entity_type: str, entity_value: str) -> dict:
    """Memeriksa reputasi URL, nomor rekening, atau nomor HP dari hasil ekstraksi."""
    return _run_lookup(entity_type, entity_value)
