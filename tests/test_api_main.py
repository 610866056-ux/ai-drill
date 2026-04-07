import unittest
from unittest.mock import patch

from apps.api.src import main


class ApiMainTests(unittest.TestCase):
    def test_root_returns_expected_shape(self):
        payload = main.root()

        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["message"], "AI Drill backend is running")
        self.assertEqual(payload["name"], main.settings.app_name)
        self.assertEqual(payload["env"], main.settings.app_env)

    def test_health_returns_healthy(self):
        self.assertEqual(main.health(), {"status": "healthy"})

    def test_health_deps_returns_healthy_when_all_ok(self):
        with patch("apps.api.src.main.check_postgres", return_value={"ok": True, "message": "postgres reachable"}), patch(
            "apps.api.src.main.check_qdrant",
            return_value={"ok": True, "message": "qdrant reachable", "collections_count": 2},
        ):
            payload = main.health_deps()

        self.assertEqual(payload["status"], "healthy")
        self.assertTrue(payload["postgres"]["ok"])
        self.assertTrue(payload["qdrant"]["ok"])

    def test_health_deps_returns_degraded_when_any_dependency_fails(self):
        with patch("apps.api.src.main.check_postgres", return_value={"ok": False, "message": "db down"}), patch(
            "apps.api.src.main.check_qdrant",
            return_value={"ok": True, "message": "qdrant reachable", "collections_count": 1},
        ):
            payload = main.health_deps()

        self.assertEqual(payload["status"], "degraded")
        self.assertFalse(payload["postgres"]["ok"])
        self.assertTrue(payload["qdrant"]["ok"])


if __name__ == "__main__":
    unittest.main()
