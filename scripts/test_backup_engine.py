import sqlite3
import tempfile
import unittest

from pathlib import Path

from backend.app.engines.vault_engine import (
    VaultError,
    encrypt_data
)

from backend.app.engines.backup_engine import (
    REQUIRED_TABLES,
    calculate_sha256,
    create_backup,
    verify_backup,
    restore_backup,
    read_vault_file
)


class BackupEngineTests(unittest.TestCase):

    PASSWORD = "PrivateMind-Test-Password"

    @classmethod
    def setUpClass(cls):

        connection = sqlite3.connect(":memory:")

        try:

            for table in REQUIRED_TABLES:

                connection.execute(
                    f'''
                    CREATE TABLE "{table}" (
                        id INTEGER PRIMARY KEY,
                        content TEXT
                    )
                    '''
                )

            connection.execute("""
                INSERT INTO conversations (content)
                VALUES ('Test conversation')
            """)

            connection.commit()

            cls.encrypted_data = encrypt_data(
                connection.serialize(),
                cls.PASSWORD
            )

        finally:

            connection.close()

    def setUp(self):

        self.temporary = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temporary.cleanup
        )

        self.root = Path(
            self.temporary.name
        )

        self.source = self.root / "test.vault"

        self.source.write_bytes(
            self.encrypted_data
        )

        self.backups = self.root / "backups"

    def test_backup_creation(self):

        result = create_backup(
            self.source,
            self.backups,
            self.PASSWORD
        )

        self.assertTrue(result["created"])

        backup = Path(result["backup_path"])

        self.assertTrue(backup.is_file())

        self.assertEqual(
            self.source.read_bytes(),
            backup.read_bytes()
        )

    def test_backup_verification(self):

        report = verify_backup(
            self.source,
            self.PASSWORD
        )

        self.assertTrue(report["verified"])

        self.assertEqual(
            report["records"]["conversations"],
            1
        )

        self.assertEqual(
            report["database_integrity"],
            "ok"
        )

    def test_wrong_password_rejected(self):

        with self.assertRaises(VaultError):

            verify_backup(
                self.source,
                "Incorrect-Test-Password"
            )

    def test_corrupted_backup_rejected(self):

        damaged = bytearray(
            self.encrypted_data
        )

        damaged[-1] ^= 1

        self.source.write_bytes(damaged)

        with self.assertRaises(VaultError):

            verify_backup(
                self.source,
                self.PASSWORD
            )

    def test_missing_backup_rejected(self):

        with self.assertRaises(VaultError):

            read_vault_file(
                self.root / "missing.vault"
            )

    def test_empty_backup_rejected(self):

        self.source.write_bytes(b"")

        with self.assertRaises(VaultError):

            verify_backup(
                self.source,
                self.PASSWORD
            )

    def test_recovery_to_new_file(self):

        recovered = self.root / "recovered.vault"

        result = restore_backup(
            self.source,
            recovered,
            self.PASSWORD
        )

        self.assertTrue(result["restored"])

        self.assertIsNone(
            result["rollback_path"]
        )

        self.assertEqual(
            calculate_sha256(
                recovered.read_bytes()
            ),
            calculate_sha256(
                self.encrypted_data
            )
        )

    def test_overwrite_protection(self):

        target = self.root / "existing.vault"

        target.write_bytes(b"preserve-existing")

        with self.assertRaises(VaultError):

            restore_backup(
                self.source,
                target,
                self.PASSWORD
            )

        self.assertEqual(
            target.read_bytes(),
            b"preserve-existing"
        )

    def test_restore_with_rollback(self):

        target = self.root / "existing.vault"

        original = b"previous-vault-data"

        target.write_bytes(original)

        result = restore_backup(
            self.source,
            target,
            self.PASSWORD,
            replace_existing=True
        )

        rollback = Path(
            result["rollback_path"]
        )

        self.assertEqual(
            rollback.read_bytes(),
            original
        )

        self.assertEqual(
            target.read_bytes(),
            self.encrypted_data
        )

    def test_corrupted_restore_preserves_target(self):

        target = self.root / "existing.vault"

        target.write_bytes(b"existing-data")

        damaged = bytearray(
            self.encrypted_data
        )

        damaged[-1] ^= 1

        self.source.write_bytes(damaged)

        with self.assertRaises(VaultError):

            restore_backup(
                self.source,
                target,
                self.PASSWORD,
                replace_existing=True
            )

        self.assertEqual(
            target.read_bytes(),
            b"existing-data"
        )

    def test_same_file_recovery_rejected(self):

        with self.assertRaises(VaultError):

            restore_backup(
                self.source,
                self.source,
                self.PASSWORD
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)