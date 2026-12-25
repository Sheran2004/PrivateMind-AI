import sqlite3
import time

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.engines.vault_engine import VaultError

from backend.app.database.vault_storage import (
    create_encrypted_snapshot,
    open_encrypted_snapshot
)


PASSWORD = "PrivateMind-Test-Password-2026"

SECRET = "PRIVATEMIND_CONFIDENTIAL_TEST_DATA"


def run_tests():

    database = sqlite3.connect(":memory:")

    database.execute("""
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY,
            content TEXT NOT NULL
        )
    """)

    database.execute(
        "INSERT INTO messages (content) VALUES (?)",
        (SECRET,)
    )

    database.execute("""
        CREATE VIRTUAL TABLE document_search
        USING fts5(content)
    """)

    database.execute(
        "INSERT INTO document_search VALUES (?)",
        ("PrivateMind artificial intelligence research",)
    )

    database.commit()

    print("[PASS] SQLite database created")

    start = time.perf_counter()

    encrypted = create_encrypted_snapshot(
        database,
        PASSWORD
    )

    elapsed = time.perf_counter() - start

    print("[PASS] AES-256-GCM encryption")
    print(f"Encryption time: {elapsed:.3f}s")

    database.close()

    with TemporaryDirectory() as folder:

        vault_path = Path(folder) / "privatemind.vault"

        vault_path.write_bytes(encrypted)

        raw_data = vault_path.read_bytes()

        assert SECRET.encode() not in raw_data
        assert not raw_data.startswith(b"SQLite format 3")

        print("[PASS] Plaintext not visible in vault")

        start = time.perf_counter()

        restored = open_encrypted_snapshot(
            raw_data,
            PASSWORD
        )

        elapsed = time.perf_counter() - start

        print(f"Unlock time: {elapsed:.3f}s")

        try:
            message = restored.execute(
                "SELECT content FROM messages"
            ).fetchone()

            assert message["content"] == SECRET

            print("[PASS] Correct password accepted")
            print("[PASS] Database restored successfully")

            search_result = restored.execute("""
                SELECT content
                FROM document_search
                WHERE document_search MATCH ?
            """, ("intelligence",)).fetchone()

            assert search_result is not None

            print("[PASS] FTS5 document search restored")

        finally:
            restored.close()

        # Incorrect password test

        try:
            connection = open_encrypted_snapshot(
                raw_data,
                "Incorrect-Password"
            )

        except VaultError:
            print("[PASS] Incorrect password rejected")

        else:
            connection.close()
            raise AssertionError(
                "Incorrect password accepted"
            )

        # Tampering detection

        tampered = bytearray(raw_data)
        tampered[-1] ^= 1

        try:
            connection = open_encrypted_snapshot(
                bytes(tampered),
                PASSWORD
            )

        except VaultError:
            print("[PASS] Vault tampering detected")

        else:
            connection.close()
            raise AssertionError(
                "Modified vault accepted"
            )

        print(f"Encrypted vault size: {len(raw_data)} bytes")

    print("\nALL PRIVATEMIND VAULT TESTS PASSED")


if __name__ == "__main__":
    run_tests()