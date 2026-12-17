
import time
import logging

from fastapi import Request

logger = logging.getLogger(__name__)


async def performance_middleware(
    request: Request,
    call_next
):
    start_time = time.perf_counter()
    response = None

    try:
        response = await call_next(request)
        return response

    finally:
        execution_time = time.perf_counter() - start_time
        execution_time_ms = execution_time * 1000

        status_code = (
            response.status_code
            if response is not None
            else 500
        )

        logger.info(
            "API: %s | Method: %s | Status: %s | Execution Time: %.2f ms",
            request.url.path,
            request.method,
            status_code,
            execution_time_ms,
        )

        if response is not None:
            response.headers["X-Process-Time"] = (
                f"{execution_time_ms:.2f}ms"
            )
