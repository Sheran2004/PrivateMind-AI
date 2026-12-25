import unittest

from pathlib import Path
from unittest.mock import patch

from backend.app.database.vault_session import (
    VaultSession
)


class VaultTimeoutTests(unittest.TestCase):

    def setUp(self):

        self.vault = VaultSession(
            Path("unused-test.vault"),
            idle_timeout_seconds=900
        )

        # Simulated unlocked session.
        # No real vault file is modified.

        self.vault._database = b"test"
        self.vault._key = b"test-key"
        self.vault._salt = b"test-salt"
        self.vault._token = "test-token"
        self.vault._last_activity = 1000.0

    def test_default_timeout(self):

        vault = VaultSession(Path("unused.vault"))

        self.assertEqual(
            vault.idle_timeout_seconds,
            900
        )

    def test_session_before_expiry(self):

        with patch(
            "backend.app.database.vault_session.time.monotonic",
            return_value=1899.0
        ):

            self.assertFalse(
                self.vault.expire_if_idle()
            )

            self.assertTrue(self.vault.unlocked)

    def test_session_expiry(self):

        with patch(
            "backend.app.database.vault_session.time.monotonic",
            return_value=1900.0
        ):

            self.assertTrue(
                self.vault.expire_if_idle()
            )

            self.assertFalse(self.vault.unlocked)

    def test_expiry_invalidates_token(self):

        with patch(
            "backend.app.database.vault_session.time.monotonic",
            return_value=2000.0
        ):

            self.vault.expire_if_idle()

            self.assertFalse(
                self.vault.authorize("test-token")
            )

    def test_expiry_clears_session_references(self):

        with patch(
            "backend.app.database.vault_session.time.monotonic",
            return_value=2000.0
        ):

            self.vault.expire_if_idle()

            self.assertIsNone(self.vault._database)
            self.assertIsNone(self.vault._key)
            self.assertIsNone(self.vault._salt)
            self.assertIsNone(self.vault._token)
            self.assertIsNone(self.vault._last_activity)

    def test_activity_renews_timeout(self):

        with patch(
            "backend.app.database.vault_session.time.monotonic",
            return_value=1800.0
        ):

            self.assertTrue(
                self.vault.touch("test-token")
            )

        with patch(
            "backend.app.database.vault_session.time.monotonic",
            return_value=2000.0
        ):

            self.assertFalse(
                self.vault.expire_if_idle()
            )

    def test_invalid_token_cannot_renew(self):

        with patch(
            "backend.app.database.vault_session.time.monotonic",
            return_value=1800.0
        ):

            self.assertFalse(
                self.vault.touch("wrong-token")
            )

            self.assertEqual(
                self.vault._last_activity,
                1000.0
            )

    def test_authorization_does_not_renew(self):

        self.assertTrue(
            self.vault.authorize("test-token")
        )

        self.assertEqual(
            self.vault._last_activity,
            1000.0
        )

    def test_locked_session_cannot_renew(self):

        self.vault.lock()

        self.assertFalse(
            self.vault.touch("test-token")
        )

    def test_manual_lock_resets_activity(self):

        self.vault.lock()

        self.assertIsNone(
            self.vault._last_activity
        )

        self.assertFalse(self.vault.unlocked)

    def test_invalid_timeout(self):

        with self.assertRaises(ValueError):

            VaultSession(
                Path("unused.vault"),
                idle_timeout_seconds=0
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)