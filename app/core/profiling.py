
import os
import pyroscope


def initialize_profiler():
    pyroscope.configure(
        application_name="fastapi-auth",

        server_address=os.getenv(
            "PYROSCOPE_SERVER",
            "http://localhost:4040"
        ),

        # CPU profiling
        enable_logging=True,

        # Memory profiling
        mem_enabled=True,

        # Memory sampling interval
        mem_heap_sample_size=512 * 1024,
    )
