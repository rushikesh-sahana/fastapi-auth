from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import asyncio
import logging
import tracemalloc

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.rate_limiter import (
    InMemoryTokenBucketRateLimiter,
    RateLimiterUnavailableError,
)
from app.core.rate_limit_middleware import rate_limit_middleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.memory_monitor import monitor_memory
from app.core.profiling import initialize_profiler
from app.db.session import engine
from app.db.base import Base
from app.core.performance_middleware import performance_middleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = app.state.settings
    monitor_task = None
    try:
        try:
            await app.state.rate_limiter.check_health()
        except RateLimiterUnavailableError:
            if app.state.rate_limit_failure_mode == "closed":
                raise
            logger.warning(
                "Redis rate limiter is unavailable at startup; "
                "fail-open policy is active"
            )
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        # Start tracing at startup so snapshots include allocations made before a leak.
        tracemalloc.start(25)
        if settings.MEMORY_DUMP_THRESHOLD_MB > 0:
            monitor_task = asyncio.create_task(
                monitor_memory(
                    settings.MEMORY_DUMP_THRESHOLD_MB,
                    max(1, settings.MEMORY_DUMP_INTERVAL_SECONDS),
                    settings.MEMORY_DUMP_DIR,
                )
            )
        yield
    finally:
        if monitor_task is not None:
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass
        try:
            await app.state.rate_limiter.close()
        finally:
            await engine.dispose()


async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers,
    )


def create_app() -> FastAPI:
    settings = get_settings()
    is_production = settings.ENVIRONMENT == "production"

    app = FastAPI(
        title=settings.PROJECT_NAME,
        lifespan=lifespan,
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
    )
    app.state.settings = settings
    if settings.RATE_LIMIT_BACKEND == "redis":
        from app.core.redis_rate_limiter import RedisTokenBucketRateLimiter

        app.state.rate_limiter = RedisTokenBucketRateLimiter(
            redis_url=settings.RATE_LIMIT_REDIS_URL or "",
            capacity=settings.RATE_LIMIT_CAPACITY,
            refill_tokens=settings.RATE_LIMIT_REFILL_TOKENS,
            refill_period_seconds=settings.RATE_LIMIT_REFILL_PERIOD_SECONDS,
            idle_ttl_seconds=settings.RATE_LIMIT_BUCKET_IDLE_TTL_SECONDS,
            key_prefix=settings.RATE_LIMIT_REDIS_KEY_PREFIX,
            max_connections=settings.RATE_LIMIT_REDIS_MAX_CONNECTIONS,
            timeout_seconds=settings.RATE_LIMIT_REDIS_TIMEOUT_SECONDS,
        )
    else:
        app.state.rate_limiter = InMemoryTokenBucketRateLimiter(
            capacity=settings.RATE_LIMIT_CAPACITY,
            refill_tokens=settings.RATE_LIMIT_REFILL_TOKENS,
            refill_period_seconds=settings.RATE_LIMIT_REFILL_PERIOD_SECONDS,
            idle_ttl_seconds=settings.RATE_LIMIT_BUCKET_IDLE_TTL_SECONDS,
            max_buckets=settings.RATE_LIMIT_MAX_BUCKETS,
            cleanup_interval=settings.RATE_LIMIT_CLEANUP_INTERVAL,
            cleanup_batch_size=settings.RATE_LIMIT_CLEANUP_BATCH_SIZE,
        )
    app.state.rate_limit_failure_mode = settings.RATE_LIMIT_REDIS_FAILURE_MODE

    app.middleware("http")(performance_middleware)
    app.middleware("http")(rate_limit_middleware)
    # Initialize profiler
    initialize_profiler()

    if settings.CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.CORS_ORIGINS,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.add_exception_handler(AppException, app_exception_handler)  # type: ignore[arg-type]
    app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)

    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
