"""Argon2id password hashing, JWT tokens, reset token utilities, and rate limiter."""

import hashlib
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, Optional, Tuple

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from argon2.low_level import Type

from app.core.config import Settings, get_settings


# Explicitly configure Argon2id per security requirements
_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_password_rehash(password_hash: str) -> bool:
    """Return True if password hash parameters should be upgraded."""
    return _password_hasher.check_needs_rehash(password_hash)


def validate_password_strength(password: str) -> Optional[str]:
    """Validate password complexity and return an error message if weak."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if len(password) > 128:
        return "Password must not exceed 128 characters."
    if not re.search(r"[A-Z]", password):
        return "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return "Password must include at least one number."
    if not re.search(r"[^A-Za-z0-9]", password):
        return "Password must include at least one special character."
    return None


def create_access_token(
    user_id: str,
    jti: str,
    expires_delta: timedelta,
    settings: Optional[Settings] = None,
) -> Tuple[str, datetime]:
    """Create signed HS256 JWT containing user ID, session JTI, and expiration."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + expires_delta
    payload: Dict[str, Any] = {
        "sub": user_id,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": "access",
    }
    token = jwt.encode(payload, cfg.JWT_SECRET_KEY, algorithm=cfg.JWT_ALGORITHM)
    return token, expires_at


def decode_access_token(
    token: str,
    settings: Optional[Settings] = None,
) -> Dict[str, Any]:
    """Decode and verify a signed JWT access token."""
    cfg = settings or get_settings()
    return jwt.decode(
        token,
        cfg.JWT_SECRET_KEY,
        algorithms=[cfg.JWT_ALGORITHM],
    )


def generate_reset_token() -> Tuple[str, str]:
    """Generate a cryptographically secure password reset token and its SHA-256 digest."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)
    return raw_token, token_hash


def hash_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a raw secret token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter keyed by client/action."""

    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_and_record(
        self, key: str, max_attempts: int, window_seconds: int
    ) -> Tuple[bool, int]:
        """Check whether key is within limit, recording attempt if allowed.

        Returns (allowed, retry_after_seconds).
        """
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_attempts:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self, key: str) -> None:
        """Clear attempts for key (e.g. after successful login or test cleanup)."""
        with self._lock:
            self._buckets.pop(key, None)

    def clear_all(self) -> None:
        """Reset all rate-limiter buckets (used in automated tests)."""
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()
