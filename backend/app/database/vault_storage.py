import sqlite3

from backend.app.engines.vault_engine import (
    encrypt_data,
    decrypt_data,
    VaultError
)


def create_encrypted_snapshot(
    connection: sqlite3.Connection,
    password: str
) -> bytes:

    if connection.in_transaction:
        raise VaultError(
            "Commit database changes before creating a snapshot."
        )

    temporary_db = sqlite3.connect(":memory:")

    try:
        connection.backup(temporary_db)

        database_bytes = temporary_db.serialize()

        return encrypt_data(
            database_bytes,
            password
        )

    finally:
        temporary_db.close()


def open_encrypted_snapshot(
    encrypted_data: bytes,
    password: str
) -> sqlite3.Connection:

    database_bytes = decrypt_data(
        encrypted_data,
        password
    )

    connection = sqlite3.connect(":memory:")

    try:
        connection.deserialize(database_bytes)

        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA temp_store = MEMORY")

        result = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if result[0] != "ok":
            raise VaultError(
                "Database integrity verification failed."
            )

        return connection

    except Exception:
        connection.close()
        raise