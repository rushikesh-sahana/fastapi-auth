"""Apply the process-local token bucket policy to every API request."""

import ipaddress
from collections.abc import Callable

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from app.api.dependencies import get_token_provider
from app.core.exceptions import InvalidTokenError
from app.core.rate_limiter import RateLimiterUnavailableError
from app.core.security import TokenType


def _request_bucket_key(request: Request) -> str:
    authorization = request.headers.get("authorization", "")
    scheme, separator, credentials = authorization.partition(" ")
    if separator and scheme.lower() == "bearer" and credentials.strip():
        try:
            payload = get_token_provider().decode(
                credentials.strip(), TokenType.ACCESS
            )
            user_id = int(payload.subject)
            if user_id > 0:
                return f"user:{user_id}"
        except (InvalidTokenError, TypeError, ValueError):
            pass

    return f"ip:{_client_ip(request)}"


def _client_ip(request: Request) -> str:
    peer = request.client.host if request.client is not None else None
    if peer is None:
        return "unknown"

    settings = request.app.state.settings
    try:
        trusted_networks = [
            ipaddress.ip_network(value, strict=False)
            for value in settings.RATE_LIMIT_TRUSTED_PROXIES
        ]
        peer_address = ipaddress.ip_address(peer)
    except ValueError:
        return peer

    if not any(peer_address in network for network in trusted_networks):
        return peer

    forwarded_for = request.headers.get("x-forwarded-for")
    if not forwarded_for:
        return peer
    try:
        chain = [
            ipaddress.ip_address(value.strip())
            for value in forwarded_for.split(",")
        ]
    except ValueError:
        return peer

    # Walk from the trusted proxy toward the client. The first untrusted hop
    # is the client address; values supplied by that client are not trusted.
    chain.append(peer_address)
    while len(chain) > 1 and any(
        chain[-1] in network for network in trusted_networks
    ):
        chain.pop()
    return str(chain[-1])


async def rate_limit_middleware(request: Request, call_next: Callable) -> Response:
    prefix = request.app.state.settings.API_V1_PREFIX.rstrip("/")
    path = request.url.path
    if request.method == "OPTIONS" or not (
        path == prefix or path.startswith(f"{prefix}/")
    ):
        return await call_next(request)

    key = _request_bucket_key(request)
    try:
        result = await request.app.state.rate_limiter.consume(key)
    except RateLimiterUnavailableError:
        if request.app.state.rate_limit_failure_mode == "open":
            return await call_next(request)
        return JSONResponse(
            status_code=503,
            content={"detail": "Rate limiting service unavailable"},
            headers={"Retry-After": "1"},
        )
    headers = {
        "X-RateLimit-Limit": str(result.limit),
        "X-RateLimit-Remaining": str(result.remaining),
    }
    if not result.allowed:
        headers["Retry-After"] = str(result.retry_after)
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded"},
            headers=headers,
        )

    response = await call_next(request)
    response.headers.update(headers)
    return response
