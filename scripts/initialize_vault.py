import sqlite3

from pathlib import Path
from getpass import getpass

from backend.app.database.db import (
    VAULT_PATH,
    DB_PATH,
    init_db
)

from backend.app.database.documents import (
    init_documents
)

from backend.app.database.metrics import (
    init_metrics
)

from backend.app.database.vault_storage import (
    create_encrypted_snapshot
)

from backend.app.engines.backup_engine import (
    verify_snapshot,
    write_recovery_file
)

from backend.app.engines.vault_engine import VaultError


def initialize_vault(path: Path, password: str):

    path = Path(path)

    if path.exists():

        raise VaultError(
            "Existing vault will not be overwritten."
        )

    connection = sqlite3.connect(":memory:")

    try:

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        connection.execute(
            "PRAGMA temp_store = MEMORY"
        )

        init_db(connection)
        init_documents(connection)
        init_metrics(connection)

        connection.commit()

        encrypted = create_encrypted_snapshot(
            connection,
            password
        )

        verify_snapshot(
            encrypted,
            password
        )

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        write_recovery_file(
            encrypted,
            path
        )

    finally:

        connection.close()


def main():

    if VAULT_PATH.is_file():

        print("Existing Secure Vault preserved.")

        return 0

    if DB_PATH.exists():

        print(
            "Legacy database detected. "
            "Use migration before initializing."
        )

        return 1

    password = getpass(
        "Create Master Password (minimum 12 characters): "
    )

    confirmation = getpass(
        "Confirm Master Password: "
    )

    if password != confirmation:

        print("Passwords do not match.")

        return 1

    try:

        initialize_vault(
            VAULT_PATH,
            password
        )

        print("Secure Vault created successfully.")

        return 0

    except VaultError as error:

        print(str(error))

        return 1


if __name__ == "__main__":

    raise SystemExit(main())