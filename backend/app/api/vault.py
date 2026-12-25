import time
import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, SecretStr

from backend.app.database.db import (
    vault,
    VAULT_PATH,
    ensure_memory_schema
)
from backend.app.engines.vault_engine import VaultError

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/api/v1/vault",
    tags=["Secure Vault"]
)

last_unlock_attempt = 0.0


class UnlockRequest(BaseModel):

    password: SecretStr


@router.get("/status")
def vault_status(request: Request):

    token = request.headers.get("X-Vault-Token")

    return {
        "configured": VAULT_PATH.is_file(),
        "unlocked": vault.unlocked,
        "session_valid": (
            vault.authorize(token)
            if token is not None
            else None
        ),
        "idle_timeout_seconds": (
            vault.idle_timeout_seconds
        ),
        "encryption": "AES-256-GCM",
        "key_derivation": "Scrypt",
        "storage_mode": "Encrypted SQLite Snapshot"
    }


@router.post("/unlock")
def unlock_vault(request: UnlockRequest):

    global last_unlock_attempt

    now = time.monotonic()

    if now - last_unlock_attempt < 3:
        raise HTTPException(
            status_code=429,
            detail="Please wait before retrying."
        )

    last_unlock_attempt = now

    password = request.password.get_secret_value()

    if not password or len(password) > 1024:
        raise HTTPException(
            status_code=400,
            detail="Invalid password."
        )

    try:

        token = vault.unlock(password)

    except VaultError:

        raise HTTPException(
            status_code=401,
            detail="Incorrect password or invalid vault."
        )

    try:

        migrated = ensure_memory_schema()

        if migrated:

            logger.info(
                "Memory database schema initialized."
            )

    except Exception:

        vault.lock()

        logger.error(
            "Memory database schema initialization failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to initialize vault database."
        ) from None
    
    vault.touch(token)

    return {
        "status": "unlocked",
        "message": "Secure Vault unlocked successfully.",
        "token": token
    }

@router.post("/lock")
def lock_vault():

    vault.lock()

    return {
        "status": "locked",
        "message": "Secure Vault locked successfully."
    }

@router.post("/activity")
def vault_activity():

    return {
        "status": "active"
    }