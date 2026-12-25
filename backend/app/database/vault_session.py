import os
import hmac
import sqlite3
import secrets
import tempfile
import time

from pathlib import Path
from threading import RLock

from fastapi import HTTPException
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from backend.app.engines.vault_engine import (
    MAGIC,
    SALT_SIZE,
    MAX_VAULT_SIZE,
    derive_key,
    VaultError
)

from backend.app.database.vault_storage import (
    open_encrypted_snapshot
)


class VaultConnection(sqlite3.Connection):

    def commit(self):

        self.vault_owner.commit_connection(self)


class VaultSession:

    def __init__(
    self,
    path: Path,
    idle_timeout_seconds: int = 900
):

        if idle_timeout_seconds <= 0:
            raise ValueError("Invalid session timeout.")

        self.path = path
        self._lock = RLock()

        self._key = None
        self._salt = None
        self._database = None
        self._token = None
        self._revision = 0

        self.idle_timeout_seconds = idle_timeout_seconds
        self._last_activity = None

    @property
    def unlocked(self):

        with self._lock:
            return self._database is not None

    def unlock(self, password: str):

        with self._lock:

            if not self.path.is_file():
                raise VaultError("Active vault not found.")

            max_file_size = MAX_VAULT_SIZE + 52

            if self.path.stat().st_size > max_file_size:
                raise VaultError("Vault size limit exceeded.")

            encrypted = self.path.read_bytes()

            connection = open_encrypted_snapshot(
                encrypted,
                password
            )

            try:

                tables = {
                    row[0]
                    for row in connection.execute("""
                        SELECT name FROM sqlite_master
                        WHERE type = 'table'
                    """)
                }

                required_tables = {
                    "conversations",
                    "messages",
                    "documents",
                    "document_chunks",
                    "document_search",
                    "inference_runs"
                }

                if not required_tables.issubset(tables):
                    raise VaultError(
                        "Required database tables are missing."
                    )

                database = connection.serialize()

            finally:
                connection.close()

            salt = encrypted[
                len(MAGIC):len(MAGIC) + SALT_SIZE
            ]

            key = derive_key(password, salt)

            self._database = database
            self._salt = salt
            self._key = key

            self._token = secrets.token_urlsafe(32)

            self._last_activity = time.monotonic()

            self._revision += 1

            return self._token

    def lock(self):

        with self._lock:

            self._database = None
            self._key = None
            self._salt = None
            self._token = None
            self._last_activity = None

            self._revision += 1

    def authorize(self, token: str):

        with self._lock:

            if self._token is None:
                return False

            return hmac.compare_digest(
                self._token.encode(),
                token.encode()
            )

    def touch(self, token: str):

        with self._lock:

            if not self.unlocked:
                return False

            if not self.authorize(token):
                return False

            self._last_activity = time.monotonic()

            return True


    def expire_if_idle(self):

        with self._lock:

            if not self.unlocked:
                return False

            if self._last_activity is None:
                return False

            idle_seconds = (
                time.monotonic() - self._last_activity
            )

            if idle_seconds >= self.idle_timeout_seconds:

                self.lock()

                return True

            return False

        
    def get_connection(self):

        with self._lock:

            if not self.unlocked:
                raise HTTPException(
                    status_code=423,
                    detail="Secure Vault is locked."
                )

            connection = sqlite3.connect(
                ":memory:",
                factory=VaultConnection
            )

            try:

                connection.deserialize(self._database)

                connection.row_factory = sqlite3.Row

                connection.execute("PRAGMA foreign_keys = ON")
                connection.execute("PRAGMA temp_store = MEMORY")

                connection.vault_owner = self
                connection.vault_revision = self._revision

                return connection

            except Exception:

                connection.close()
                raise

    def commit_connection(self, connection):

        with self._lock:

            if not self.unlocked:
                raise VaultError("Vault is locked.")

            if connection.vault_revision != self._revision:
                raise VaultError(
                    "Database revision conflict."
                )

            sqlite3.Connection.commit(connection)

            database = connection.serialize()

            if len(database) > MAX_VAULT_SIZE:
                raise VaultError("Vault size limit exceeded.")

            nonce = os.urandom(12)

            header = MAGIC + self._salt + nonce

            ciphertext = AESGCM(self._key).encrypt(
                nonce,
                database,
                header
            )

            encrypted = header + ciphertext

            self._atomic_write(encrypted)

            self._database = database
            self._revision += 1

            connection.vault_revision = self._revision

    def _atomic_write(self, data: bytes):

        temporary_path = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=self.path.parent,
                prefix=".vault_",
                suffix=".tmp",
                delete=False
            ) as temporary:

                temporary_path = Path(temporary.name)

                temporary.write(data)
                temporary.flush()

                os.fsync(temporary.fileno())

            os.replace(temporary_path, self.path)

        finally:

            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)