import unittest
from unittest.mock import MagicMock, patch

from packages.health.checks import check_postgres, check_qdrant


class PostgresChecksTests(unittest.TestCase):
    @patch("packages.health.checks.psycopg.connect")
    def test_check_postgres_success(self, mock_connect):
        conn = MagicMock()
        cursor_ctx = MagicMock()
        cursor = MagicMock()

        cursor_ctx.__enter__.return_value = cursor
        conn.cursor.return_value = cursor_ctx
        mock_connect.return_value = conn

        payload = check_postgres(
            host="127.0.0.1",
            port=5432,
            db="ai_drill",
            user="ai_drill",
            password="secret",
        )

        self.assertEqual(payload, {"ok": True, "message": "postgres reachable"})
        mock_connect.assert_called_once()
        cursor.execute.assert_called_once_with("SELECT 1;")
        cursor.fetchone.assert_called_once()
        conn.close.assert_called_once()

    @patch("packages.health.checks.psycopg.connect", side_effect=RuntimeError("connection failed"))
    def test_check_postgres_failure(self, _mock_connect):
        payload = check_postgres(
            host="127.0.0.1",
            port=5432,
            db="ai_drill",
            user="ai_drill",
            password="secret",
        )

        self.assertFalse(payload["ok"])
        self.assertIn("connection failed", payload["message"])


class QdrantChecksTests(unittest.TestCase):
    @patch("packages.health.checks.QdrantClient")
    def test_check_qdrant_success(self, mock_client_cls):
        client = MagicMock()
        info = MagicMock()
        info.collections = [object(), object(), object()]
        client.get_collections.return_value = info
        mock_client_cls.return_value = client

        payload = check_qdrant(url="http://127.0.0.1:6333", api_key="")

        self.assertEqual(payload["ok"], True)
        self.assertEqual(payload["message"], "qdrant reachable")
        self.assertEqual(payload["collections_count"], 3)
        mock_client_cls.assert_called_once_with(url="http://127.0.0.1:6333", api_key=None, timeout=3.0)

    @patch("packages.health.checks.QdrantClient", side_effect=RuntimeError("qdrant unavailable"))
    def test_check_qdrant_failure(self, _mock_client_cls):
        payload = check_qdrant(url="http://127.0.0.1:6333", api_key="")

        self.assertFalse(payload["ok"])
        self.assertIn("qdrant unavailable", payload["message"])


if __name__ == "__main__":
    unittest.main()
