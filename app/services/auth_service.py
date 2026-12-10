import asyncio
import uuid

from app.core.exceptions import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    InvalidCredentialsError,
    InvalidTokenError,
    UserNotFoundError,
)
from app.core.security import PasswordHasher, TokenProvider, TokenType
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.token import TokenPair
from app.schemas.user import UserCreate, UserLogin


class AuthService:
    """Use-cases for registration, login and token refresh.

    Depends only on abstractions, so storage/hashing/token strategies can be swapped.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        password_hasher: PasswordHasher,
        token_provider: TokenProvider,
    ) -> None:
        self._user_repository = user_repository
        self._password_hasher = password_hasher
        self._token_provider = token_provider

    async def register_user(self, payload: UserCreate) -> User:
        if await self._user_repository.get_by_email(payload.email):
            raise EmailAlreadyRegisteredError()

        hashed_password = await asyncio.to_thread(self._password_hasher.hash, payload.password)
        user = User(
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hashed_password,
        )
        return await self._user_repository.create(user)

    async def login(self, payload: UserLogin) -> TokenPair:
        user = await self._user_repository.get_by_email(payload.email)

        is_valid = await asyncio.to_thread(
            self._password_hasher.verify,
            payload.password,
            user.hashed_password if user else None,
        )
        if user is None or not is_valid:
            raise InvalidCredentialsError()
        if not user.is_active:
            raise InactiveUserError()

        return self._issue_token_pair(user)

    async def refresh_tokens(self, refresh_token: str) -> TokenPair:
        payload = self._token_provider.decode(refresh_token, TokenType.REFRESH)
        try:
            user_id = uuid.UUID(payload.subject)
        except ValueError as exc:
            raise InvalidTokenError() from exc

        user = await self._user_repository.get_by_id(user_id)
        if user is None:
            raise InvalidTokenError()
        if not user.is_active:
            raise InactiveUserError()

        return self._issue_token_pair(user)

    async def find_user_by_id(self, user_id: int) -> User:
        user = await self._user_repository.find_user_by(user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    def _issue_token_pair(self, user: User) -> TokenPair:
        subject = str(user.id)
        return TokenPair(
            access_token=self._token_provider.create_access_token(subject)
            # refresh_token=self._token_provider.create_refresh_token(subject),
        )
