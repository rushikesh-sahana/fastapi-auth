# """Capture a Python allocation snapshot when process RSS crosses a limit."""
#
# import asyncio
# import logging
# import os
# from datetime import datetime, timezone
# from pathlib import Path
# import tracemalloc
#
# logger = logging.getLogger(__name__)
#
#
# def _rss_bytes() -> int:
#     """Return resident memory from Linux procfs (the app's Docker/Linux target)."""
#     with open("/proc/self/statm", encoding="ascii") as statm:
#         resident_pages = int(statm.read().split()[1])
#     return resident_pages * os.sysconf("SC_PAGE_SIZE")
#
#
# def write_snapshot(directory: str, reason: str = "threshold") -> Path:
#     """Persist a snapshot of traced Python allocations and return its path."""
#     dump_dir = Path(directory)
#     dump_dir.mkdir(parents=True, exist_ok=True)
#     stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
#     path = dump_dir / f"heap-{reason}-{os.getpid()}-{stamp}.snapshot"
#     tracemalloc.take_snapshot().dump(str(path))
#     return path
#
#
# async def monitor_memory(threshold_mb: int, interval_seconds: int, dump_dir: str) -> None:
#     """Take one tracemalloc snapshot after RSS reaches the configured threshold."""
#     threshold = threshold_mb * 1024 * 1024
#     while True:
#         await asyncio.sleep(interval_seconds)
#         try:
#             rss = _rss_bytes()
#             if rss >= threshold:
#                 path = await asyncio.to_thread(write_snapshot, dump_dir)
#                 logger.warning(
#                     "Memory threshold reached (RSS %.1f MiB, limit %d MiB); "
#                     "Python allocation snapshot saved to %s",
#                     rss / (1024 * 1024),
#                     threshold_mb,
#                     path,
#                 )
#                 return
#         except (OSError, ValueError, IndexError):
#             logger.exception("Could not inspect process memory or write snapshot")

"""Monitor process memory and automatically capture Python allocation snapshots."""

import asyncio
import logging
import os
import time
import tracemalloc

from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)


def _rss_bytes() -> int:
    """Return resident memory from Linux procfs."""

    with open("/proc/self/statm", encoding="ascii") as statm:
        resident_pages = int(statm.read().split()[1])

    return resident_pages * os.sysconf("SC_PAGE_SIZE")


def write_snapshot(directory: str, reason: str = "threshold") -> Path:
    """Save a Python allocation snapshot."""

    dump_dir = Path(directory)
    dump_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S_%fZ"
    )

    path = dump_dir / (
        f"heap-{reason}-{os.getpid()}-{stamp}.snapshot"
    )

    snapshot = tracemalloc.take_snapshot()
    snapshot.dump(str(path))

    return path


async def monitor_memory(
    threshold_mb: int,
    interval_seconds: int,
    dump_dir: str,
) -> None:

    threshold = threshold_mb * 1024 * 1024

    consecutive_checks = 2
    high_memory_count = 0

    cooldown_seconds = 60
    last_dump_time = 0.0

    if not tracemalloc.is_tracing():
        tracemalloc.start(25)

    logger.info(
        "Memory monitor started. Threshold: %d MB",
        threshold_mb,
    )

    while True:

        await asyncio.sleep(max(1, interval_seconds))

        try:

            rss = _rss_bytes()
            rss_mb = rss / (1024 * 1024)

            logger.info(
                "Current process RSS memory: %.2f MB",
                rss_mb,
            )

            if rss >= threshold:
                high_memory_count += 1
            else:
                high_memory_count = 0

            if high_memory_count < consecutive_checks:
                continue

            if time.monotonic() - last_dump_time < cooldown_seconds:
                continue

            path = await asyncio.to_thread(
                write_snapshot,
                dump_dir,
            )

            logger.warning(
                "MEMORY THRESHOLD EXCEEDED: %.2f MB. "
                "Snapshot generated: %s",
                rss_mb,
                path,
            )

            last_dump_time = time.monotonic()
            high_memory_count = 0

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception(
                "Could not inspect process memory or write snapshot"
            )
