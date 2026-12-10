from fastapi import APIRouter, status

from app.api.dependencies import AuthServiceDep
from app.schemas.token import RefreshTokenRequest, TokenPair
from app.schemas.user import UserCreate, UserLogin, UserRead

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register_user(payload: UserCreate, auth_service: AuthServiceDep) -> UserRead:
    user = await auth_service.register_user(payload)
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenPair)
async def login(payload: UserLogin, auth_service: AuthServiceDep) -> TokenPair:
    return await auth_service.login(payload)


@router.post("/refresh", response_model=TokenPair)
async def refresh_tokens(payload: RefreshTokenRequest, auth_service: AuthServiceDep) -> TokenPair:
    return await auth_service.refresh_tokens(payload.refresh_token)


@router.post("/users/{user_id}", response_model=UserRead)
async def user_by(user_id:int, auth_service: AuthServiceDep) -> UserRead:
    user = await auth_service.find_user_by_id(user_id)
    return UserRead.model_validate(user)
