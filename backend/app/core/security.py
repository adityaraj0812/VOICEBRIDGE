"""Authentication, password hashing, JWT tokens, and encryption-at-rest utilities."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.core.config import get_settings


def hash_password(plain_password: str) -> str:
    """Hash a password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(subject: str, role: str, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None


class EncryptionService:
    """
    Envelope/symmetric encryption abstraction for sensitive data at rest.

    When ENCRYPTION_KEY is configured, encrypts/decrypts payloads with Fernet (AES-128-CBC + HMAC).
    In cloud production, swap this provider with KMS-backed envelope encryption.
    """

    def __init__(self, key: Optional[str] = None) -> None:
        settings = get_settings()
        raw_key = key if key is not None else settings.ENCRYPTION_KEY
        self._fernet: Optional[Fernet] = None
        if raw_key and raw_key.strip():
            self._fernet = Fernet(raw_key.strip().encode("utf-8"))

    @property
    def enabled(self) -> bool:
        return self._fernet is not None

    def encrypt_bytes(self, data: bytes) -> bytes:
        if not self._fernet:
            return data
        return self._fernet.encrypt(data)

    def decrypt_bytes(self, data: bytes) -> bytes:
        if not self._fernet:
            return data
        try:
            return self._fernet.decrypt(data)
        except InvalidToken as exc:
            raise ValueError("Unable to decrypt protected asset with current ENCRYPTION_KEY.") from exc
