import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, SecretStr, Field

from backend.app.database.db import (
    VAULT_PATH,
    DATA_DIR
)

from backend.app.engines.backup_engine import (
    create_backup,
    verify_backup
)

from backend.app.engines.vault_engine import VaultError


router = APIRouter(
    prefix="/api/v1/backups",
    tags=["Backup Management"]
)

BACKUP_DIRECTORY = DATA_DIR / "backups"


class BackupRequest(BaseModel):

    password: SecretStr = Field(
        min_length=1,
        max_length=1024
    )


class VerifyRequest(BackupRequest):

    filename: str = Field(
        min_length=1,
        max_length=200
    )


def resolve_backup(filename: str):

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]*\.vault",
        filename
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid backup filename."
        )

    path = BACKUP_DIRECTORY / filename

    if (
        path.resolve().parent
        != BACKUP_DIRECTORY.resolve()
        or path.is_symlink()
        or not path.is_file()
    ):

        raise HTTPException(
            status_code=404,
            detail="Backup not found."
        )

    return path


@router.get("")
def list_backups():

    backups = []

    if BACKUP_DIRECTORY.exists():

        for path in sorted(
            BACKUP_DIRECTORY.glob("*.vault"),
            reverse=True
        ):

            if not path.is_file() or path.is_symlink():
                continue

            stats = path.stat()

            backups.append({
                "filename": path.name,
                "size_bytes": stats.st_size,
                "modified_at": stats.st_mtime
            })

    return {
        "backups": backups,
        "total": len(backups)
    }


@router.post("/create")
def create(request: BackupRequest):

    try:

        report = create_backup(
            VAULT_PATH,
            BACKUP_DIRECTORY,
            request.password.get_secret_value()
        )

        report.pop("backup_path", None)

        return report

    except VaultError:

        raise HTTPException(
            status_code=400,
            detail="Backup verification failed. Check your password."
        ) from None

    except OSError:

        raise HTTPException(
            status_code=500,
            detail="Unable to create backup."
        ) from None


@router.post("/verify")
def verify(request: VerifyRequest):

    path = resolve_backup(
        request.filename
    )

    try:

        return verify_backup(
            path,
            request.password.get_secret_value()
        )

    except VaultError:

        raise HTTPException(
            status_code=400,
            detail="Incorrect password or invalid backup."
        ) from None

    except OSError:

        raise HTTPException(
            status_code=500,
            detail="Unable to read backup."
        ) from None