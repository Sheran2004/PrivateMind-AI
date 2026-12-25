import sqlite3
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlcipher3 import dbapi2 as sqlcipher


def test_encryption():
    password = secrets.token_hex(32)

    with TemporaryDirectory() as folder:
        db_path = Path(folder) / "test_vault.db"

        # Create encrypted database
        conn = sqlcipher.connect(str(db_path))

        version = conn.execute(
            "PRAGMA cipher_version"
        ).fetchone()

        assert version and version[0], "SQLCipher unavailable"

        print("SQLCipher version:", version[0])

        conn.execute(f"PRAGMA key = '{password}'")

        conn.execute("""
            CREATE TABLE private_messages (
                id INTEGER PRIMARY KEY,
                content TEXT NOT NULL
            )
        """)

        conn.execute(
            "INSERT INTO private_messages (content) VALUES (?)",
            ("PRIVATEMIND_SECRET_DATA",)
        )

        # Verify encrypted full-text search compatibility
        conn.execute("""
            CREATE VIRTUAL TABLE document_search
            USING fts5(content)
        """)

        conn.execute(
            "INSERT INTO document_search VALUES (?)",
            ("PrivateMind document intelligence",)
        )

        conn.commit()
        conn.close()

        # Test correct password
        conn = sqlcipher.connect(str(db_path))

        try:
            conn.execute(f"PRAGMA key = '{password}'")

            result = conn.execute(
                "SELECT content FROM private_messages"
            ).fetchone()

            assert result[0] == "PRIVATEMIND_SECRET_DATA"

            print("[PASS] Correct password access")

            result = conn.execute("""
                SELECT content FROM document_search
                WHERE document_search MATCH 'intelligence'
            """).fetchone()

            assert result is not None

            print("[PASS] Encrypted FTS5 search")

        finally:
            conn.close()

        # Test incorrect password
        conn = sqlcipher.connect(str(db_path))

        try:
            conn.execute("PRAGMA key = 'wrong-password'")

            conn.execute(
                "SELECT * FROM private_messages"
            ).fetchall()

        except sqlcipher.DatabaseError:
            print("[PASS] Incorrect password rejected")

        else:
            raise AssertionError("Wrong password accepted")

        finally:
            conn.close()

        # Test standard SQLite access
        conn = sqlite3.connect(str(db_path))

        try:
            conn.execute(
                "SELECT * FROM private_messages"
            ).fetchall()

        except sqlite3.DatabaseError:
            print("[PASS] Standard SQLite access blocked")

        else:
            raise AssertionError("Unencrypted access possible")

        finally:
            conn.close()

        # Check raw database contents
        raw_data = db_path.read_bytes()

        assert not raw_data.startswith(b"SQLite format 3")
        assert b"PRIVATEMIND_SECRET_DATA" not in raw_data

        print("[PASS] Plaintext data not found")

        print("\nPRIVATEMIND ENCRYPTION TEST PASSED")


if __name__ == "__main__":
    test_encryption()