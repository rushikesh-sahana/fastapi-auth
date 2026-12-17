import pytest
from httpx import AsyncClient

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
ME_URL = "/api/v1/users/me"
USER_FIND_URL = "/api/v1/auth/users"

VALID_USER = {"email": "John@Example.com", "full_name": "John Doe", "password": "StrongPass1"}


async def _register_and_login(client: AsyncClient) -> dict:
    registration = await client.post(REGISTER_URL, json=VALID_USER)
    response = await client.post(
        LOGIN_URL, json={"email": VALID_USER["email"], "password": VALID_USER["password"]}
    )
    return {
        **response.json(),
        "user_id": registration.json()["id"],
        "email": registration.json()["email"],
    }


@pytest.mark.asyncio
async def test_register_success_normalizes_email(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=VALID_USER)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "john@example.com"
    assert "password" not in body and "hashed_password" not in body


@pytest.mark.asyncio
async def test_register_duplicate_email_returns_409(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_USER)
    response = await client.post(REGISTER_URL, json=VALID_USER)
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_register_weak_password_returns_422(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json={**VALID_USER, "password": "weakpassword"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_success_returns_token_pair(client: AsyncClient) -> None:
    tokens = await _register_and_login(client)
    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"] and tokens["refresh_token"]


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_USER)
    response = await client.post(
        LOGIN_URL, json={"email": VALID_USER["email"], "password": "WrongPass1"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_unknown_user_returns_401(client: AsyncClient) -> None:
    response = await client.post(LOGIN_URL, json={"email": "no@one.com", "password": "Whatever1"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_authentication(client: AsyncClient) -> None:
    assert (await client.get(ME_URL)).status_code == 401


@pytest.mark.asyncio
async def test_me_returns_current_user(client: AsyncClient) -> None:
    tokens = await _register_and_login(client)
    response = await client.get(ME_URL, headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert response.status_code == 200
    assert response.json()["email"] == "john@example.com"


@pytest.mark.asyncio
async def test_refresh_token_cannot_be_used_as_access_token(client: AsyncClient) -> None:
    tokens = await _register_and_login(client)
    response = await client.get(ME_URL, headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_returns_new_token_pair(client: AsyncClient) -> None:
    tokens = await _register_and_login(client)
    response = await client.post(REFRESH_URL, json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 200
    assert response.json()["access_token"]


@pytest.mark.asyncio
async def test_access_token_cannot_be_used_to_refresh(client: AsyncClient) -> None:
    tokens = await _register_and_login(client)
    response = await client.post(REFRESH_URL, json={"refresh_token": tokens["access_token"]})
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_find_user_by_id_success(client: AsyncClient) -> None:

    tokens = await _register_and_login(client)

    response = await client.post(
        f"{USER_FIND_URL}/{tokens['user_id']}",
        headers={
            "Authorization": f"Bearer {tokens['access_token']}"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == tokens["user_id"]
    assert data["email"] == tokens["email"]
