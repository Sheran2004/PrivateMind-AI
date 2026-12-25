import os
import sqlite3
import hashlib
import tempfile
import time

from pathlib import Path
from getpass import getpass

from backend.app.database.db import DB_PATH

from backend.app.database.vault_storage import (
    create_encrypted_snapshot,
    open_encrypted_snapshot
)


SOURCE_PATH = Path(DB_PATH)

VAULT_PATH = SOURCE_PATH.parent / "privatemind.migration.vault"


def database_fingerprint(connection):

    digest = hashlib.sha256()

    for line in connection.iterdump():
        digest.update(line.encode("utf-8"))
        digest.update(b"\n")

    return digest.hexdigest()


def table_summary(connection):

    tables = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """).fetchall()

    summary = {}

    for table in tables:

        name = table[0]

        safe_name = '"' + name.replace('"', '""') + '"'

        count = connection.execute(
            f"SELECT COUNT(*) FROM {safe_name}"
        ).fetchone()[0]

        summary[name] = count

    return summary


def migrate():

    print("=" * 50)
    print("PrivateMind AI - Secure Vault Migration")
    print("=" * 50)

    print(f"\nSource database: {SOURCE_PATH}")
    print(f"Encrypted vault: {VAULT_PATH}")

    if not SOURCE_PATH.is_file():
        raise RuntimeError("Existing database not found.")

    if VAULT_PATH.exists():
        raise RuntimeError(
            "Migration vault already exists. "
            "Refusing to overwrite."
        )

    password = getpass("\nCreate master password: ")
    confirmation = getpass("Confirm master password: ")

    if password != confirmation:
        raise RuntimeError("Passwords do not match.")

    if len(password) < 12:
        raise RuntimeError(
            "Password must contain at least 12 characters."
        )

    print("\nOpening existing database in read-only mode...")

    source = sqlite3.connect(
        SOURCE_PATH.resolve().as_uri() + "?mode=ro",
        uri=True
    )

    temp_path = None

    try:

        integrity = source.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        if integrity != "ok":
            raise RuntimeError(
                "Source database integrity check failed."
            )

        print("[PASS] Source database integrity")

        original_summary = table_summary(source)

        original_fingerprint = database_fingerprint(source)

        print("\nExisting database records:")

        for table, count in original_summary.items():
            print(f"  {table}: {count}")

        start = time.perf_counter()

        encrypted = create_encrypted_snapshot(
            source,
            password
        )

        elapsed = time.perf_counter() - start

        print(f"\n[PASS] Snapshot encrypted in {elapsed:.3f}s")

        # Save encrypted bytes to a temporary file

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=VAULT_PATH.parent,
            prefix=".vault_",
            suffix=".tmp",
            delete=False
        ) as temp:

            temp_path = Path(temp.name)

            temp.write(encrypted)
            temp.flush()

            os.fsync(temp.fileno())

        # Verify the encrypted file before publishing

        restored = open_encrypted_snapshot(
            temp_path.read_bytes(),
            password
        )

        try:

            restored_summary = table_summary(restored)

            restored_fingerprint = database_fingerprint(
                restored
            )

            if original_summary != restored_summary:
                raise RuntimeError(
                    "Database record counts do not match."
                )

            if original_fingerprint != restored_fingerprint:
                raise RuntimeError(
                    "Database fingerprint mismatch."
                )

            print("[PASS] All table record counts match")
            print("[PASS] Database fingerprint matches")
            print("[PASS] Encrypted vault successfully unlocked")

        finally:
            restored.close()

        # Publish without overwriting an existing vault

        os.link(temp_path, VAULT_PATH)

        print("\n" + "=" * 50)
        print("ENCRYPTED MIGRATION COPY CREATED")
        print("=" * 50)

        print(f"\nVault size: {VAULT_PATH.stat().st_size} bytes")
        print(f"Vault location: {VAULT_PATH}")

        print("\nOriginal database preserved.")
        print("Application cutover is still pending.")

    finally:

        source.close()

        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    migrate()