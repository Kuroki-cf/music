import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from repertoire_api.app import create_app
from repertoire_api.config import Settings


class FakeQuery:
    def __init__(self, data=None):
        self.data = data or []

    def __getattr__(self, _name):
        return lambda *_args, **_kwargs: self

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeAuth:
    def get_user(self, token):
        role = "admin" if token == "admin-token" else "viewer"
        user = SimpleNamespace(
            id=f"{role}-id",
            email=f"{role}@example.test",
            app_metadata={"role": role},
        )
        return SimpleNamespace(user=user)


class FakeDatabase:
    def __init__(self):
        self.auth = FakeAuth()
        self.last_rpc = None

    def table(self, _name):
        return FakeQuery()

    def rpc(self, name, params):
        self.last_rpc = (name, params)
        return FakeQuery(
            [
                {
                    "id": params["p_request_id"],
                    "artist_name": "Artist",
                    "song_title": "Song",
                    "source": "tiktok",
                    "status": "open",
                    "votes": 2,
                }
            ]
        )


def test_settings():
    return Settings(
        supabase_url="https://example.supabase.co",
        supabase_key="test-service-role-key",
    )


class ApiSecurityTests(unittest.TestCase):
    def setUp(self):
        self.database = FakeDatabase()
        app = create_app(settings=test_settings(), database=self.database)
        self.client = TestClient(app)

    def test_health_is_public(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_admin_route_rejects_missing_token(self):
        response = self.client.post("/artists", json={"name": "Artist"})
        self.assertEqual(response.status_code, 401)

    def test_admin_route_rejects_non_admin_user(self):
        response = self.client.get(
            "/admin/requests",
            headers={"Authorization": "Bearer viewer-token"},
        )
        self.assertEqual(response.status_code, 403)

    def test_admin_role_can_read_admin_queue(self):
        response = self.client.get(
            "/admin/requests",
            headers={"Authorization": "Bearer admin-token"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_request_models_reject_unknown_fields(self):
        response = self.client.post(
            "/requests",
            json={
                "artist_name": "Artist",
                "song_title": "Song",
                "unexpected": "value",
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_vote_uses_atomic_database_function(self):
        request_id = "68cf6090-6741-4c93-8221-b67a9e438ae6"
        response = self.client.post(f"/requests/{request_id}/vote")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["votes"], 2)
        self.assertEqual(
            self.database.last_rpc,
            (
                "increment_song_request_votes",
                {"p_request_id": request_id},
            ),
        )

    def test_invalid_resource_id_is_rejected(self):
        response = self.client.post("/requests/not-a-uuid/vote")
        self.assertEqual(response.status_code, 422)


class SettingsTests(unittest.TestCase):
    def test_from_env_accepts_supabase_secret_key(self):
        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_secret_test",
            },
            clear=True,
        ):
            settings = Settings.from_env()

        self.assertEqual(settings.supabase_key, "sb_secret_test")
        self.assertIsNone(settings.gemini_api_key)

    def test_from_env_requires_explicit_ai_keyword_opt_in(self):
        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_secret_test",
                "GEMINI_API_KEY": "gemini-test-key",
            },
            clear=True,
        ):
            disabled = Settings.from_env()

        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_secret_test",
                "ENABLE_AI_KEYWORDS": "true",
                "GEMINI_API_KEY": "gemini-test-key",
            },
            clear=True,
        ):
            enabled = Settings.from_env()

        self.assertIsNone(disabled.gemini_api_key)
        self.assertEqual(enabled.gemini_api_key, "gemini-test-key")

    def test_from_env_rejects_publishable_key_for_server(self):
        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_publishable_test",
            },
            clear=True,
        ):
            with self.assertRaisesRegex(RuntimeError, "not a publishable key"):
                Settings.from_env()


if __name__ == "__main__":
    unittest.main()
