import os

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-test-secret-key-1234")

from collections.abc import AsyncIterator  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.api.dependencies import get_user_repository  # noqa: E402
from app.core.exceptions import EmailAlreadyRegisteredError  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.repositories.user_repository import UserRepository  # noqa: E402


class InMemoryUserRepository(UserRepository):
    """Test double proving the service layer is decoupled from PostgreSQL."""

    async def find_user_by(self, user_id: int) -> User | None:
        return await self.get_by_id(user_id)

    def __init__(self) -> None:
        self._users: dict[int, User] = {}

    async def get_by_id(self, user_id: int) -> User | None:
        return self._users.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        return next((u for u in self._users.values() if u.email == email), None)

    async def create(self, user: User) -> User:
        if await self.get_by_email(user.email):
            raise EmailAlreadyRegisteredError()
        user.id = user.id or len(self._users) + 1
        user.is_active = True if user.is_active is None else user.is_active
        user.created_at = datetime.now(timezone.utc)
        self._users[user.id] = user
        return user


@pytest_asyncio.fixture
async def client() -> AsyncIterator[AsyncClient]:
    repository = InMemoryUserRepository()
    app.dependency_overrides[get_user_repository] = lambda: repository
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client
    app.dependency_overrides.clear()
