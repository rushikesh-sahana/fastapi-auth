import threading
import tracemalloc
import psutil
import os
import time
from pathlib import Path


class MemoryMonitor:

    def __init__(self):
        self.process = psutil.Process(os.getpid())
        self.running = False

    def monitor(self):

        Path("memory_dumps").mkdir(exist_ok=True)

        if not tracemalloc.is_tracing():
            tracemalloc.start(15)

        while self.running:

            memory_mb = (
                self.process.memory_info().rss / (1024 * 1024)
            )

            print(f"Memory usage: {memory_mb:.2f} MB")

            if memory_mb > 500:

                snapshot = tracemalloc.take_snapshot()

                filename = (
                    f"memory_dumps/memory-{int(time.time())}.snapshot"
                )

                snapshot.dump(filename)

                print(f"Memory snapshot saved: {filename}")

                time.sleep(60)

            time.sleep(10)

    def start(self):

        self.running = True

        self.thread = threading.Thread(
            target=self.monitor,
            daemon=True
        )

        self.thread.start()

    def stop(self):

        self.running = False

        self.thread.join(timeout=5)