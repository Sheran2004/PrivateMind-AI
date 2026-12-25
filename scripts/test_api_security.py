import asyncio
import time
import unittest

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import main
from backend.app.api import vault as vault_api

from backend.app.database.vault_session import (
    VaultSession
)


class APISecurityTests(unittest.TestCase):

    def setUp(self):

        self.vault = VaultSession(
            Path("unused-test.vault")
        )

        self.vault._database = b"test-database"
        self.vault._token = "test-session-token"
        self.vault._last_activity = time.monotonic()

        self.headers = {
            "X-Vault-Token": "test-session-token"
        }

        patches = [
            patch.object(
                main,
                "vault",
                self.vault
            ),
            patch.object(
                vault_api,
                "vault",
                self.vault
            ),
            patch.object(
                main,
                "request_lock",
                asyncio.Lock()
            ),
            patch.object(
                vault_api,
                "VAULT_PATH",
                Path("unused-test.vault")
            )
        ]

        for mock in patches:

            mock.start()

            self.addCleanup(mock.stop)

        self.client = TestClient(
            main.app,
            base_url="http://127.0.0.1",
            raise_server_exceptions=False
        )

        self.client.__enter__()

        self.addCleanup(
            self.client.__exit__,
            None,
            None,
            None
        )

    def test_public_vault_status(self):

        response = self.client.get(
            "/api/v1/vault/status"
        )

        self.assertEqual(response.status_code, 200)

    def test_locked_vault_rejected(self):

        self.vault.lock()

        response = self.client.get(
            "/api/v1/conversations",
            headers=self.headers
        )

        self.assertEqual(response.status_code, 423)

    def test_missing_token_rejected(self):

        response = self.client.get(
            "/api/v1/conversations"
        )

        self.assertEqual(response.status_code, 401)

    def test_invalid_token_rejected(self):

        response = self.client.get(
            "/api/v1/conversations",
            headers={
                "X-Vault-Token": "invalid-token"
            }
        )

        self.assertEqual(response.status_code, 401)

    def test_expired_session_rejected(self):

        self.vault._last_activity = (
            time.monotonic() - 901
        )

        response = self.client.post(
            "/api/v1/vault/activity",
            headers=self.headers
        )

        self.assertEqual(response.status_code, 423)

        self.assertFalse(self.vault.unlocked)

    def test_valid_session_activity(self):

        response = self.client.post(
            "/api/v1/vault/activity",
            headers=self.headers
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["status"],
            "active"
        )

    def test_disallowed_origin(self):

        response = self.client.get(
            "/api/v1/vault/status",
            headers={
                "Origin": "https://untrusted.invalid"
            }
        )

        self.assertEqual(response.status_code, 403)

    def test_invalid_host(self):

        response = self.client.get(
            "/api/v1/vault/status",
            headers={
                "Host": "untrusted.invalid"
            }
        )

        self.assertEqual(response.status_code, 400)

    def test_validation_error_hides_input(self):

        response = self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json={
                "message": {
                    "secret": "DEMO_PRIVATE_VALUE"
                },
                "model": "auto"
            }
        )

        self.assertEqual(response.status_code, 422)

        self.assertNotIn(
            "DEMO_PRIVATE_VALUE",
            response.text
        )

        self.assertEqual(
            response.json()["error_code"],
            "VALIDATION_ERROR"
        )

    def test_invalid_password_input_hidden(self):

        response = self.client.post(
            "/api/v1/vault/unlock",
            json={
                "password": {
                    "secret": "DEMO_PASSWORD_VALUE"
                }
            }
        )

        self.assertEqual(response.status_code, 422)

        self.assertNotIn(
            "DEMO_PASSWORD_VALUE",
            response.text
        )

    def test_unexpected_error_hidden(self):

        with patch.object(
            main,
            "get_hardware_resources",
            side_effect=RuntimeError(
                "DEMO_INTERNAL_SECRET"
            )
        ):

            response = self.client.get(
                "/api/v1/system/hardware"
            )

        self.assertEqual(response.status_code, 500)

        self.assertNotIn(
            "DEMO_INTERNAL_SECRET",
            response.text
        )

        self.assertEqual(
            response.json()["error_code"],
            "INTERNAL_ERROR"
        )

    def test_no_store_header(self):

        response = self.client.get(
            "/api/v1/vault/status"
        )

        self.assertEqual(
            response.headers["Cache-Control"],
            "no-store"
        )

    def test_error_no_store_header(self):

        response = self.client.get(
            "/api/v1/conversations"
        )

        self.assertEqual(response.status_code, 401)

        self.assertEqual(
            response.headers["Cache-Control"],
            "no-store"
        )

    def test_security_response_header(self):

        response = self.client.get(
            "/api/v1/vault/status"
        )

        self.assertEqual(
            response.headers["X-Content-Type-Options"],
            "nosniff"
        )

    def test_polling_does_not_renew_session(self):

        previous_activity = self.vault._last_activity

        self.client.get(
            "/api/v1/vault/status",
            headers=self.headers
        )

        self.assertEqual(
            self.vault._last_activity,
            previous_activity
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)