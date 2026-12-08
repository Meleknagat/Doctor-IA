"""Field-level encryption for sensitive free text and file blobs (encryption at rest)."""
from __future__ import annotations

import hashlib

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from .config import get_settings

_fernet = Fernet(get_settings().field_encryption_key.encode())


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet.encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    return _fernet.decrypt(token)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class EncryptedText(TypeDecorator):
    """Transparent Fernet encryption. Ciphertext never contains plaintext; DB dumps stay opaque."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return _fernet.encrypt(value.encode("utf-8")).decode("ascii")

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return _fernet.decrypt(value.encode("ascii")).decode("utf-8")
        except InvalidToken:  # key rotated or corrupted row: never crash a whole listing
            return "[unreadable: encryption key mismatch]"
