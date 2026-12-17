
import uuid
import logging
import os
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass

import objgraph
from fastapi import APIRouter, Query
from app.core.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/leaks", tags=["leaks"])

employees: list = []

@dataclass
class Employee:
    id: str
    role: str


@router.get("/leak")
def create_leak(
    count: int = Query(default=20000, ge=1, le=100000)
):
    logger.info("Leak demo triggered; retaining %d employees", count)

    if not tracemalloc.is_tracing():
        tracemalloc.start(25)

    dump_dir = Path(get_settings().MEMORY_DUMP_DIR)
    dump_dir.mkdir(parents=True, exist_ok=True)

    employees.extend(
        Employee(str(uuid.uuid4()), "Developer")
        for _ in range(count)
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    snapshot_file = dump_dir / f"heap-leak-{os.getpid()}-{stamp}.snapshot"
    tracemalloc.take_snapshot().dump(str(snapshot_file))

    common_types = [
        {"type": type_name, "count": object_count}
        for type_name, object_count in objgraph.most_common_types(limit=20)
    ]

    logger.warning(
        "Retained %d employees total; tracemalloc snapshot: %s",
        len(employees),
        snapshot_file,
    )

    return {
        "created": count,
        "retained_total": len(employees),
        "employee_objects": len(employees),
        "heap_snapshot": str(snapshot_file),
        "top_object_types": common_types,
    }


@router.get("/objects")
def inspect_objects(limit: int = Query(default=20, ge=1, le=100)):
    """Return the most common live Python object types."""
    return {
        "employee_count": len(employees),
        "most_common_types": [
            {"type": type_name, "count": count}
            for type_name, count in objgraph.most_common_types(limit=limit)
        ],
        "note": "Counts are live object counts, not bytes used.",
    }


@router.get("/backrefs")
def inspect_employee_backrefs():
    """Write a DOT graph showing references keeping an Employee alive."""
    if not employees:
        return {"detail": "No Employee objects exist yet; call /leaks/leak first."}

    dump_dir = Path(get_settings().MEMORY_DUMP_DIR)
    dump_dir.mkdir(parents=True, exist_ok=True)
    graph_file = dump_dir / f"employee-backrefs-{uuid.uuid4().hex}.dot"

    # Inspect one retained object. Its path back to the module-level employees
    # list makes the demo's retaining reference visible in the graph.
    objgraph.show_backrefs(
        employees[-1],
        max_depth=5,
        filename=str(graph_file),
    )

    return {
        "employee_count": len(employees),
        "object_graph": str(graph_file),
        "format": "Graphviz DOT",
        "note": "Open the DOT file with Graphviz to render the reference graph.",
    }
