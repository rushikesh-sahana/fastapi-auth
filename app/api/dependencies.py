from datetime import timedelta
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import InactiveUserError, InvalidTokenError
from app.core.security import (
    BcryptPasswordHasher,
    JwtTokenProvider,
    PasswordHasher,
    TokenProvider,
    TokenType,
)
from app.db.session import get_db_session
from app.models.user import User
from app.repositories.book_repository import BookRepository, SqlAlchemyBookRepository
from app.repositories.article_repository import ArticleRepository, SqlAlchemyArticleRepository
from app.repositories.post_like_repository import (
    PostLikeRepository,
    SqlAlchemyPostLikeRepository,
)
from app.repositories.post_repository import SqlAlchemyPostRepository, PostRepository
from app.repositories.user_repository import SqlAlchemyUserRepository, UserRepository
from app.services.auth_service import AuthService
from app.services.article_service import ArticleService
from app.services.post_like_service import PostLikeService
from app.services.post_service import PostService

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_password_hasher() -> PasswordHasher:
    return BcryptPasswordHasher()


@lru_cache
def get_token_provider() -> TokenProvider:
    settings = get_settings()
    return JwtTokenProvider(
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        access_token_ttl=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        refresh_token_ttl=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def get_user_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> UserRepository:
    return SqlAlchemyUserRepository(session)

def get_book_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BookRepository:
    return SqlAlchemyBookRepository(session)

def get_post_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PostRepository:
    return SqlAlchemyPostRepository(session)


def get_article_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ArticleRepository:
    return SqlAlchemyArticleRepository(session)


def get_post_like_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PostLikeRepository:
    return SqlAlchemyPostLikeRepository(session)


def get_post_service(
        post_repository:Annotated[PostRepository,Depends(get_post_repository)]
)-> PostService:
    return PostService(post_repository)


def get_article_service(
    article_repository: Annotated[ArticleRepository, Depends(get_article_repository)],
) -> ArticleService:
    return ArticleService(article_repository)


def get_post_like_service(
    post_like_repository: Annotated[
        PostLikeRepository,
        Depends(get_post_like_repository),
    ],
) -> PostLikeService:
    return PostLikeService(post_like_repository)


def get_auth_service(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    token_provider: Annotated[TokenProvider, Depends(get_token_provider)],
) -> AuthService:
    return AuthService(user_repository, password_hasher, token_provider)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    token_provider: Annotated[TokenProvider, Depends(get_token_provider)],
) -> User:
    if credentials is None:
        raise InvalidTokenError("Not authenticated")

    payload = token_provider.decode(credentials.credentials, TokenType.ACCESS)
    try:
        user_id = int(payload.subject)
    except ValueError as exc:
        raise InvalidTokenError() from exc

    user = await user_repository.get_by_id(user_id)
    if user is None:
        raise InvalidTokenError()
    if not user.is_active:
        raise InactiveUserError()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
PostServiceDep = Annotated[PostService, Depends(get_post_service)]
ArticleServiceDep = Annotated[ArticleService, Depends(get_article_service)]
PostLikeServiceDep = Annotated[PostLikeService, Depends(get_post_like_service)]
