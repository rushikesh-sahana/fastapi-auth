from unittest.mock import MagicMock

import pytest

from app.core.exceptions import UserNotFoundError
from app.models import User
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService


@pytest.fixture
def mock_repo():
    return MagicMock(spec=UserRepository)


@pytest.fixture
def service(mock_repo):
    return AuthService(mock_repo, MagicMock(), MagicMock())


@pytest.mark.asyncio
async def test_get_user_found(service, mock_repo):
    user = User(
        id=1,
        email="user@example.com",
        full_name="Rushi",
        hashed_password="hashed-password",
        is_active=True,
    )
    mock_repo.find_user_by.return_value = user

    result = await service.find_user_by_id(1)

    assert result is user
    mock_repo.find_user_by.assert_called_once_with(1)

@pytest.mark.asyncio
async def test_get_user_not_found(service, mock_repo):
    mock_repo.find_user_by.return_value = None

    with pytest.raises(UserNotFoundError) as exc_info:
        await service.find_user_by_id(99)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "User not found"



