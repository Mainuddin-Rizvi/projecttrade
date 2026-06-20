"""Broker credential encryption.

Broker secrets (API keys, TOTP secrets, etc.) are stored encrypted at rest in the
`broker_credentials` table. If no key is configured we degrade to a clearly-marked
plaintext fallback so local dev still works, but production should always set
`CREDENTIAL_ENCRYPTION_KEY`.
"""
from __future__ import annotations

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_PLAINTEXT_PREFIX = "plain:"


def _fernet() -> Fernet | None:
    key = settings.credential_encryption_key.strip()
    if not key:
        return None
    try:
        # Accept a raw Fernet key, or derive one deterministically from any string.
        if len(key) == 44:
            return Fernet(key.encode())
        derived = base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest())
        return Fernet(derived)
    except (ValueError, TypeError):
        logger.warning("Invalid CREDENTIAL_ENCRYPTION_KEY; falling back to plaintext storage.")
        return None


def encrypt_dict(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    f = _fernet()
    if f is None:
        return _PLAINTEXT_PREFIX + base64.urlsafe_b64encode(raw).decode()
    return f.encrypt(raw).decode()


def decrypt_dict(token: str) -> dict:
    if not token:
        return {}
    if token.startswith(_PLAINTEXT_PREFIX):
        raw = base64.urlsafe_b64decode(token[len(_PLAINTEXT_PREFIX):].encode())
        return json.loads(raw)
    f = _fernet()
    if f is None:
        return {}
    try:
        return json.loads(f.decrypt(token.encode()))
    except (InvalidToken, ValueError):
        logger.warning("Failed to decrypt broker credentials (key mismatch?).")
        return {}
