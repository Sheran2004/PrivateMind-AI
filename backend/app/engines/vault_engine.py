import os
import hashlib

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag


MAGIC = b"PMVAULT1"

SALT_SIZE = 16
NONCE_SIZE = 12
KEY_SIZE = 32
TAG_SIZE = 16

HEADER_SIZE = len(MAGIC) + SALT_SIZE + NONCE_SIZE

MAX_VAULT_SIZE = 64 * 1024 * 1024


class VaultError(Exception):
    pass


def derive_key(password: str, salt: bytes) -> bytes:

    if not password:
        raise VaultError("Password cannot be empty.")

    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**17,
        r=8,
        p=1,
        dklen=KEY_SIZE,
        maxmem=256 * 1024 * 1024
    )


def encrypt_data(data: bytes, password: str) -> bytes:

    if len(password) < 12:
        raise VaultError(
            "Master password must contain at least 12 characters."
        )

    if len(data) > MAX_VAULT_SIZE:
        raise VaultError("Vault size limit exceeded.")

    salt = os.urandom(SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)

    key = derive_key(password, salt)

    header = MAGIC + salt + nonce

    aes = AESGCM(key)

    ciphertext = aes.encrypt(
        nonce,
        data,
        header
    )

    return header + ciphertext


def decrypt_data(
    encrypted_data: bytes,
    password: str
) -> bytes:

    if len(encrypted_data) < HEADER_SIZE + TAG_SIZE:
        raise VaultError("Invalid vault file.")

    if len(encrypted_data) > (
        MAX_VAULT_SIZE + HEADER_SIZE + TAG_SIZE
    ):
        raise VaultError("Vault size limit exceeded.")

    if not encrypted_data.startswith(MAGIC):
        raise VaultError("Unsupported vault format.")

    salt_start = len(MAGIC)
    salt_end = salt_start + SALT_SIZE

    salt = encrypted_data[salt_start:salt_end]

    nonce = encrypted_data[
        salt_end:salt_end + NONCE_SIZE
    ]

    header = encrypted_data[:HEADER_SIZE]

    ciphertext = encrypted_data[HEADER_SIZE:]

    key = derive_key(password, salt)

    aes = AESGCM(key)

    try:
        return aes.decrypt(
            nonce,
            ciphertext,
            header
        )

    except InvalidTag as exc:
        raise VaultError(
            "Incorrect password or corrupted vault."
        ) from exc