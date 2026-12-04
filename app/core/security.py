import base64
import hashlib
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum

import bcrypt
import jwt

from app.core.exceptions import InvalidTokenError


# --------------------------------------------------------------------------- #
# Password hashing
# --------------------------------------------------------------------------- #
class PasswordHasher(ABC):
    @abstractmethod
    def hash(self, plain_password: str) -> str: ...

    @abstractmethod
    def verify(self, plain_password: str, hashed_password: str | None) -> bool: ...


class BcryptPasswordHasher(PasswordHasher):
    """Bcrypt hasher. Passwords are SHA-256 pre-hashed to bypass bcrypt's 72-byte limit."""

    def __init__(self, rounds: int = 12) -> None:
        self._rounds = rounds
        # Used to equalise timing when the user does not exist.
        self._dummy_hash = self.hash("dummy-password-for-timing")

    @staticmethod
    def _prehash(plain_password: str) -> bytes:
        digest = hashlib.sha256(plain_password.encode("utf-8")).digest()
        return base64.b64encode(digest)

    def hash(self, plain_password: str) -> str:
        salt = bcrypt.gensalt(rounds=self._rounds)
        return bcrypt.hashpw(self._prehash(plain_password), salt).decode("utf-8")

    def verify(self, plain_password: str, hashed_password: str | None) -> bool:
        target = hashed_password or self._dummy_hash
        matches = bcrypt.checkpw(self._prehash(plain_password), target.encode("utf-8"))
        return matches and hashed_password is not None


# --------------------------------------------------------------------------- #
# Tokens
# --------------------------------------------------------------------------- #
class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


@dataclass(frozen=True, slots=True)
class TokenPayload:
    subject: str
    token_type: TokenType
    expires_at: datetime
    jti: str


class TokenProvider(ABC):
    @abstractmethod
    def create_access_token(self, subject: str) -> str: ...

    @abstractmethod
    def create_refresh_token(self, subject: str) -> str: ...

    @abstractmethod
    def decode(self, token: str, expected_type: TokenType) -> TokenPayload: ...


class JwtTokenProvider(TokenProvider):
    def __init__(
        self,
        secret_key: str,
        algorithm: str,
        access_token_ttl: timedelta,
        refresh_token_ttl: timedelta,
    ) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._access_token_ttl = access_token_ttl
        self._refresh_token_ttl = refresh_token_ttl

    def create_access_token(self, subject: str) -> str:
        return self._encode(subject, TokenType.ACCESS, self._access_token_ttl)

    def create_refresh_token(self, subject: str) -> str:
        return self._encode(subject, TokenType.REFRESH, self._refresh_token_ttl)

    def decode(self, token: str, expected_type: TokenType) -> TokenPayload:
        try:
            claims = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={"require": ["exp", "iat", "sub", "type", "jti"]},
            )
        except jwt.PyJWTError as exc:
            raise InvalidTokenError() from exc

        if claims["type"] != expected_type.value:
            raise InvalidTokenError("Wrong token type")

        return TokenPayload(
            subject=claims["sub"],
            token_type=TokenType(claims["type"]),
            expires_at=datetime.fromtimestamp(claims["exp"], tz=timezone.utc),
            jti=claims["jti"],
        )

    def _encode(self, subject: str, token_type: TokenType, ttl: timedelta) -> str:
        now = datetime.now(timezone.utc)
        claims = {
            "sub": subject,
            "type": token_type.value,
            "iat": now,
            "exp": now + ttl,
            "jti": uuid.uuid4().hex,
        }
        return jwt.encode(claims, self._secret_key, algorithm=self._algorithm)
