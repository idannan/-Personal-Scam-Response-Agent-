"""TASK-206: threat lookup tool (offline; HTTP/DB boundaries patched)."""

import unittest
from unittest.mock import call, patch

from tools.threat_lookup_tool import threat_lookup_tool

DSN = "postgresql://user:pass@127.0.0.1:5432/pulih"
SETTINGS = ("test-key", 8.0, 3)


def invoke(entity_type: str, entity_value: str) -> dict:
    return threat_lookup_tool.invoke(
        {"entity_type": entity_type, "entity_value": entity_value}
    )


class ThreatLookupToolTest(unittest.TestCase):
    @patch("tools.threat_lookup_tool._safe_browsing_settings", return_value=SETTINGS)
    @patch("tools.threat_lookup_tool._safe_browsing_lookup")
    def test_url_match_is_phishing_with_095_score(self, lookup, _settings) -> None:
        url = "https://scam.example"
        lookup.return_value = {
            "matches": [
                {"threatType": "SOCIAL_ENGINEERING", "threat": {"url": url}}
            ]
        }

        result = invoke("url", url)

        lookup.assert_called_once_with(url, "test-key", 8.0)
        self.assertEqual(result["entity"], url)
        self.assertEqual(result["source"], "safe_browsing")
        self.assertTrue(result["is_blacklisted"])
        self.assertEqual(result["threat_score"], 0.95)
        self.assertEqual(result["category"], "Phishing Link")
        self.assertEqual(result["report_count"], 0)
        self.assertNotIn("error", result)

    @patch("tools.threat_lookup_tool._safe_browsing_settings", return_value=SETTINGS)
    @patch("tools.threat_lookup_tool._safe_browsing_lookup", return_value={"matches": []})
    def test_clean_url_uses_005_score(self, _lookup, _settings) -> None:
        result = invoke("url", "https://clean.example")

        self.assertFalse(result["is_blacklisted"])
        self.assertEqual(result["threat_score"], 0.05)
        self.assertEqual(result["category"], "Clean")

    @patch("tools.threat_lookup_tool._safe_browsing_settings", return_value=SETTINGS)
    @patch("tools.threat_lookup_tool._safe_browsing_lookup", side_effect=RuntimeError("timeout"))
    @patch("tools.threat_lookup_tool.time.sleep")
    def test_safe_browsing_retries_three_attempts_then_degrades(
        self, sleep, lookup, _settings
    ) -> None:
        result = invoke("url", "https://slow.example")

        self.assertEqual(lookup.call_count, 3)
        self.assertEqual(sleep.call_args_list, [call(0.5), call(1.0)])
        self.assertFalse(result["is_blacklisted"])
        self.assertEqual(result["threat_score"], 0.0)
        self.assertEqual(result["category"], "Unverified")
        self.assertIn("timeout", result["error"])

    @patch("tools.threat_lookup_tool._safe_browsing_settings", return_value=("", 8.0, 3))
    @patch("tools.threat_lookup_tool._safe_browsing_lookup")
    def test_missing_api_key_short_circuits(self, lookup, _settings) -> None:
        result = invoke("url", "https://scam.example")

        lookup.assert_not_called()
        self.assertIn("GOOGLE_SAFE_BROWSING_API_KEY", result["error"])
        self.assertEqual(result["category"], "Unverified")

    @patch("tools.threat_lookup_tool._database_url", return_value=DSN)
    @patch(
        "tools.threat_lookup_tool._query_blacklist_db",
        return_value={"scam_category": "Fake Transfer", "report_count": 4},
    )
    def test_account_alias_normalizes_value_and_uses_report_count(
        self, query, _dsn
    ) -> None:
        result = invoke("account", "123 456 7890")

        query.assert_called_once_with("bank_account", "1234567890", DSN)
        self.assertEqual(result["entity"], "1234567890")
        self.assertEqual(result["source"], "blacklist_db")
        self.assertTrue(result["is_blacklisted"])
        self.assertEqual(result["threat_score"], 1.0)
        self.assertEqual(result["category"], "Fake Transfer")
        self.assertEqual(result["report_count"], 4)

    @patch("tools.threat_lookup_tool._database_url", return_value=DSN)
    @patch("tools.threat_lookup_tool._query_blacklist_db", return_value=None)
    def test_phone_is_normalized_and_checked_against_blacklist(
        self, query, _dsn
    ) -> None:
        result = invoke("phone", "+62 812-3456-7890")

        query.assert_called_once_with("phone", "081234567890", DSN)
        self.assertEqual(result["entity"], "081234567890")
        self.assertFalse(result["is_blacklisted"])
        self.assertEqual(result["threat_score"], 0.0)
        self.assertEqual(result["category"], "Unreported")

    @patch("tools.threat_lookup_tool._database_url", return_value=DSN)
    @patch(
        "tools.threat_lookup_tool._query_blacklist_db",
        side_effect=RuntimeError('relation "blacklist_entries" does not exist'),
    )
    def test_missing_table_degrades_without_raising(self, _query, _dsn) -> None:
        result = invoke("bank_account", "1234567890")

        self.assertFalse(result["is_blacklisted"])
        self.assertEqual(result["category"], "Unverified")
        self.assertIn("blacklist_entries", result["error"])

    @patch("tools.threat_lookup_tool._database_url", return_value="")
    def test_missing_database_url_degrades(self, _dsn) -> None:
        result = invoke("bank_account", "1234567890")

        self.assertEqual(result["category"], "Unverified")
        self.assertIn("DATABASE_URL", result["error"])

    def test_unsupported_entity_type_degrades(self) -> None:
        result = invoke("email", "user@example.com")

        self.assertEqual(result["source"], "unknown")
        self.assertFalse(result["is_blacklisted"])
        self.assertIn("unsupported entity_type", result["error"])


if __name__ == "__main__":
    unittest.main()
