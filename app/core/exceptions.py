from fastapi import status


class AppException(Exception):
    """Base class for all domain errors that map cleanly to an HTTP response."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    detail: str = "Internal server error"
    headers: dict[str, str] | None = None

    def __init__(self, detail: str | None = None) -> None:
        if detail is not None:
            self.detail = detail
        super().__init__(self.detail)


class EmailAlreadyRegisteredError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "A user with this email already exists"


class UserNotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "User not found"


class PostNotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "Post not found"


class ArticleNotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "Article not found"


class ArticleVersionConflictError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Article was changed by another request; reload it and retry"


class InvalidCredentialsError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Incorrect email or password"
    headers = {"WWW-Authenticate": "Bearer"}


class InvalidTokenError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Invalid or expired token"
    headers = {"WWW-Authenticate": "Bearer"}


class InactiveUserError(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    detail = "User account is inactive"
