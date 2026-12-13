"""PIN hashing, session tokens and input rules for the demo login. Nothing here logs or returns
a PIN, a token or a hash by itself."""

import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta

PBKDF2_ROUNDS = 200_000
SESSION_DAYS = 7
NICKNAME_RE = re.compile(r"[A-Za-z0-9 ]{2,20}")
PIN_RE = re.compile(r"[0-9]{4}")


def clean_nickname(raw: str) -> str | None:
    """The nickname trimmed, or None if it breaks the rules (2 to 20 letters, digits, spaces)."""
    text = " ".join(raw.split())
    return text if NICKNAME_RE.fullmatch(text) else None


def nickname_key(nickname: str) -> str:
    return " ".join(nickname.split()).lower()


def valid_pin(pin: str) -> bool:
    return PIN_RE.fullmatch(pin) is not None


def new_salt() -> str:
    return secrets.token_hex(16)


def hash_pin(pin: str, salt_hex: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt_hex), PBKDF2_ROUNDS).hex()


def verify_pin(pin: str, salt_hex: str, expected_hash: str) -> bool:
    try:
        actual = hash_pin(pin, salt_hex)
    except ValueError:  # a salt that is not hexadecimal can never match
        return False
    return hmac.compare_digest(actual, expected_hash)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def now() -> datetime:
    return datetime.now(UTC)


def iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def session_expiry(start: datetime | None = None) -> datetime:
    return (start or now()) + timedelta(days=SESSION_DAYS)
