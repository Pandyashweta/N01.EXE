"""Backend API tests for auth, tenant isolation, URL validation, and settings."""

import unittest
from fastapi.testclient import TestClient

from backend.app.main import app


class TestBackendAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def _register_and_headers(self, email: str) -> dict[str, str]:
        resp = self.client.post(
            "/api/auth/register",
            json={"email": email, "password": "StrongPassword123!", "full_name": "Test User"},
        )
        if resp.status_code == 409:
            resp = self.client.post("/api/auth/login", json={"email": email, "password": "StrongPassword123!"})
        self.assertIn(resp.status_code, (200, 201))
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_default_workspace_requires_no_credentials_and_chat_works(self) -> None:
        resp = self.client.get("/api/repositories")
        self.assertEqual(resp.status_code, 200)
        bad_token = self.client.get("/api/repositories", headers={"Authorization": "Bearer invalid.token.here"})
        self.assertEqual(bad_token.status_code, 401)
        chat = self.client.post("/api/chat", json={"repo_id": None, "message": "What is N01?"})
        self.assertEqual(chat.status_code, 200)
        self.assertIn("reply", chat.json())

    def test_repo_url_validation_and_cross_user_isolation(self) -> None:
        h1 = self._register_and_headers("alice_n01@example.com")
        h2 = self._register_and_headers("bob_n01@example.com")

        # Reject non-GitHub or file:// URLs
        bad = self.client.post("/api/repositories", json={"url": "file:///etc/passwd"}, headers=h1)
        self.assertEqual(bad.status_code, 400)

        # Alice creates a valid GitHub repo
        ok = self.client.post(
            "/api/repositories",
            json={"url": "https://github.com/colinhacks/zod", "preferred_ref": "v4.5.4"},
            headers=h1,
        )
        self.assertEqual(ok.status_code, 201)
        repo_id = ok.json()["id"]

        # Bob cannot access Alice's repo analysis/tasks/evaluations
        cross = self.client.get(f"/api/repositories/{repo_id}/tasks", headers=h2)
        self.assertEqual(cross.status_code, 404)

    def test_settings_roundtrip_hides_api_key(self) -> None:
        h = self._register_and_headers("carol_n01@example.com")
        upd = self.client.put(
            "/api/settings",
            json={
                "ai_provider": "ollama",
                "ai_model": "qwen2.5-coder:3b",
                "ollama_base_url": "http://localhost:11434",
                "hosted_api_key": "sk-secret-value",
            },
            headers=h,
        )
        self.assertEqual(upd.status_code, 200)
        got = self.client.get("/api/settings", headers=h).json()
        self.assertTrue(got["has_hosted_key"])
        self.assertNotIn("sk-secret-value", str(got))

    def test_case_insensitive_email_apostrophe_name_and_delete_account(self) -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={"email": "Ryan.ONeill@example.com", "password": "StrongPassword123!", "full_name": "Patrick O'Neill"},
        )
        self.assertIn(reg.status_code, (200, 201))
        login = self.client.post(
            "/api/auth/login",
            json={"email": "ryan.oneill@example.com", "password": "StrongPassword123!"},
        )
        self.assertEqual(login.status_code, 200)
        h = {"Authorization": f"Bearer {login.json()['access_token']}"}
        self.assertEqual(self.client.get("/api/auth/me", headers=h).json()["full_name"], "Patrick O'Neill")

        # Delete account and verify subsequent access fails
        deleted = self.client.delete("/api/auth/me", headers=h)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me", headers=h).status_code, 401)

    def test_readiness_headers_idempotency_and_pagination(self) -> None:
        ready = self.client.get("/api/ready")
        self.assertEqual(ready.status_code, 200)
        self.assertIn("X-Request-ID", ready.headers)
        self.assertEqual(ready.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(ready.headers.get("X-Frame-Options"), "DENY")

        h = self._register_and_headers("idem_n01@example.com")
        repo = self.client.post(
            "/api/repositories",
            json={"url": "https://github.com/colinhacks/zod", "preferred_ref": "v4.5.4"},
            headers=h,
        )
        self.assertEqual(repo.status_code, 201)
        repo_id = repo.json()["id"]

        # Duplicate cleanup action with same Idempotency-Key returns same job_id
        j1 = self.client.post(f"/api/repositories/{repo_id}/cleanup", headers={**h, "Idempotency-Key": "k-123"})
        j2 = self.client.post(f"/api/repositories/{repo_id}/cleanup", headers={**h, "Idempotency-Key": "k-123"})
        self.assertEqual(j1.status_code, 200)
        self.assertEqual(j2.status_code, 200)
        self.assertEqual(j1.json()["job_id"], j2.json()["job_id"])
        self.assertTrue(j2.json()["deduplicated"])

        paged = self.client.get("/api/repositories?limit=1&offset=0", headers=h)
        self.assertEqual(paged.status_code, 200)
        self.assertLessEqual(len(paged.json()), 1)


if __name__ == "__main__":
    unittest.main()
