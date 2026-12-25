import argparse
import json

from pathlib import Path
from getpass import getpass

from backend.app.database.db import (
    VAULT_PATH,
    DATA_DIR
)

from backend.app.engines.backup_engine import (
    create_backup,
    verify_backup,
    restore_backup
)

from backend.app.engines.vault_engine import (
    VaultError
)


BACKUP_DIRECTORY = DATA_DIR / "backups"


def list_backups():

    if not BACKUP_DIRECTORY.exists():

        print("No managed backups found.")

        return

    backups = sorted(
        BACKUP_DIRECTORY.glob("*.vault"),
        reverse=True
    )

    if not backups:

        print("No managed backups found.")

        return

    print("\n=== AVAILABLE BACKUPS ===")

    for backup in backups:

        print(
            f"{backup.name} | "
            f"{backup.stat().st_size:,} bytes"
        )


def main():

    parser = argparse.ArgumentParser(
        description="PrivateMind Secure Vault Backup Manager"
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True
    )

    commands.add_parser("create")

    commands.add_parser("list")

    verify_parser = commands.add_parser(
        "verify"
    )

    verify_parser.add_argument(
        "path",
        type=Path
    )

    recover_parser = commands.add_parser(
        "recover"
    )

    recover_parser.add_argument(
        "backup",
        type=Path
    )

    recover_parser.add_argument(
        "destination",
        type=Path
    )

    restore_parser = commands.add_parser(
        "restore"
    )

    restore_parser.add_argument(
        "backup",
        type=Path
    )

    args = parser.parse_args()

    if args.command == "list":

        list_backups()

        return 0

    if args.command == "restore":

        print("WARNING: Stop the PrivateMind backend first.")
        print("Restoring replaces the current active vault.")
        print("A rollback copy will be preserved.")

        confirmation = input(
            "Type RESTORE to continue: "
        )

        if confirmation != "RESTORE":

            print("Restore cancelled.")

            return 1

    password = getpass(
        "Enter Master Password: "
    )

    try:

        if args.command == "create":

            report = create_backup(
                VAULT_PATH,
                BACKUP_DIRECTORY,
                password
            )

        elif args.command == "recover":

            if (
                args.destination.resolve()
                == VAULT_PATH.resolve()
            ):

                raise VaultError(
                    "Cannot overwrite the active vault "
                    "using the recovery command."
                )

            report = restore_backup(
                args.backup,
                args.destination,
                password,
                replace_existing=False
            )

        elif args.command == "restore":

            report = restore_backup(
                args.backup,
                VAULT_PATH,
                password,
                replace_existing=True
            )

        else:

            report = verify_backup(
                args.path,
                password
            )
        print(json.dumps(
            report,
            indent=4
        ))

        return 0

    except VaultError as error:

        print(f"Backup operation failed: {error}")

        return 1

    except OSError:

        print("Backup file operation failed.")

        return 1

    finally:

        password = None


if __name__ == "__main__":

    raise SystemExit(main())