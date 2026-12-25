import os
import hashlib
import sqlite3
import tempfile
import uuid

from pathlib import Path
from datetime import datetime, timezone

from backend.app.engines.vault_engine import (
    MAX_VAULT_SIZE,
    HEADER_SIZE,
    TAG_SIZE,
    VaultError
)

from backend.app.database.vault_storage import (
    open_encrypted_snapshot
)


MAX_ENCRYPTED_SIZE = (
    MAX_VAULT_SIZE + HEADER_SIZE + TAG_SIZE
)

REQUIRED_TABLES = {
    "conversations",
    "messages",
    "documents",
    "document_chunks",
    "document_search",
    "inference_runs"
}

SUMMARY_TABLES = [
    "conversations",
    "messages",
    "documents",
    "document_chunks",
    "document_embeddings",
    "memories",
    "memory_embeddings",
    "memory_settings",
    "inference_runs"
]


def calculate_sha256(data: bytes) -> str:

    return hashlib.sha256(data).hexdigest()


def read_vault_file(path: Path) -> bytes:

    path = Path(path)

    if not path.is_file():

        raise VaultError("Vault file not found.")

    with path.open("rb") as file:

        data = file.read(MAX_ENCRYPTED_SIZE + 1)

    if not data:

        raise VaultError("Vault file is empty.")

    if len(data) > MAX_ENCRYPTED_SIZE:

        raise VaultError("Vault size limit exceeded.")

    return data


def verify_snapshot(
    encrypted_data: bytes,
    password: str
):

    connection = None

    try:

        connection = open_encrypted_snapshot(
            encrypted_data,
            password
        )

        tables = {
            row[0]
            for row in connection.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """)
        }

        if not REQUIRED_TABLES.issubset(tables):

            raise VaultError(
                "Required database tables are missing."
            )

        foreign_key_error = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchone()

        if foreign_key_error is not None:

            raise VaultError(
                "Database relationship integrity check failed."
            )

        summary = {}

        for table in SUMMARY_TABLES:

            if table in tables:

                summary[table] = connection.execute(
                    f'SELECT COUNT(*) FROM "{table}"'
                ).fetchone()[0]

        return {
            "verified": True,
            "encryption": "AES-256-GCM",
            "database_integrity": "ok",
            "foreign_key_integrity": "ok",
            "required_tables": "ok",
            "size_bytes": len(encrypted_data),
            "sha256": calculate_sha256(encrypted_data),
            "records": summary
        }

    except sqlite3.DatabaseError:

        raise VaultError(
            "Backup does not contain a valid database."
        ) from None

    finally:

        if connection is not None:

            connection.close()


def verify_backup(
    backup_path: Path,
    password: str
):

    backup_path = Path(backup_path)

    encrypted_data = read_vault_file(
        backup_path
    )

    report = verify_snapshot(
        encrypted_data,
        password
    )

    return {
        "filename": backup_path.name,
        **report
    }


def create_backup(
    vault_path: Path,
    backup_directory: Path,
    password: str
):

    vault_path = Path(vault_path)

    backup_directory = Path(
        backup_directory
    )

    encrypted_data = read_vault_file(
        vault_path
    )

    verification = verify_snapshot(
        encrypted_data,
        password
    )

    backup_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%SZ")

    unique_id = uuid.uuid4().hex[:8]

    filename = (
        f"privatemind-{timestamp}-"
        f"{unique_id}.vault"
    )

    backup_path = backup_directory / filename

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=backup_directory,
            prefix=".vault_",
            suffix=".tmp",
            delete=False
        ) as temporary:

            temporary_path = Path(
                temporary.name
            )

            temporary.write(encrypted_data)

            temporary.flush()

            os.fsync(temporary.fileno())

        copied_data = read_vault_file(
            temporary_path
        )

        copied_hash = calculate_sha256(
            copied_data
        )

        if copied_hash != verification["sha256"]:

            raise VaultError(
                "Backup copy verification failed."
            )

        # Publish without overwriting existing files.

        os.link(
            temporary_path,
            backup_path
        )

        return {
            "created": True,
            "filename": filename,
            "backup_path": str(backup_path),
            **verification
        }

    finally:

        if temporary_path is not None:

            temporary_path.unlink(
                missing_ok=True
            )

def write_recovery_file(
    data: bytes,
    destination: Path,
    expected_current_hash: str | None = None
):

    destination = Path(destination)

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix=".vault_",
            suffix=".tmp",
            delete=False
        ) as temporary:

            temporary_path = Path(
                temporary.name
            )

            temporary.write(data)
            temporary.flush()

            os.fsync(temporary.fileno())

        if calculate_sha256(
            read_vault_file(temporary_path)
        ) != calculate_sha256(data):

            raise VaultError(
                "Recovery file verification failed."
            )

        if expected_current_hash is None:

            # Create without overwriting.

            os.link(
                temporary_path,
                destination
            )

        else:

            current_data = read_vault_file(
                destination
            )

            if calculate_sha256(
                current_data
            ) != expected_current_hash:

                raise VaultError(
                    "Target vault changed during recovery."
                )

            # Atomically replace the target vault.

            os.replace(
                temporary_path,
                destination
            )

    finally:

        if temporary_path is not None:

            temporary_path.unlink(
                missing_ok=True
            )


def restore_backup(
    backup_path: Path,
    target_path: Path,
    password: str,
    replace_existing: bool = False
):

    backup_path = Path(backup_path)
    target_path = Path(target_path)

    if backup_path.resolve() == target_path.resolve():

        raise VaultError(
            "Backup and recovery destination must differ."
        )

    if (
        target_path.exists()
        and backup_path.exists()
        and os.path.samefile(
            backup_path,
            target_path
        )
    ):

        raise VaultError(
            "Backup and target refer to the same file."
        )

    encrypted_data = read_vault_file(
        backup_path
    )

    verification = verify_snapshot(
        encrypted_data,
        password
    )

    rollback_path = None
    current_hash = None

    if target_path.exists():

        if not replace_existing:

            raise VaultError(
                "Recovery destination already exists."
            )

        current_data = read_vault_file(
            target_path
        )

        current_hash = calculate_sha256(
            current_data
        )

        timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%dT%H%M%SZ")

        unique_id = uuid.uuid4().hex[:8]

        rollback_path = target_path.with_name(
            f"{target_path.name}.rollback-"
            f"{timestamp}-{unique_id}"
        )

        write_recovery_file(
            current_data,
            rollback_path
        )

    else:

        target_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

    write_recovery_file(
        encrypted_data,
        target_path,
        expected_current_hash=current_hash
    )

    return {
        "restored": True,
        "restored_path": str(target_path),
        "rollback_path": (
            str(rollback_path)
            if rollback_path is not None
            else None
        ),
        **verification
    }