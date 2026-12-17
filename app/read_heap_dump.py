
import tracemalloc

snapshot_file = (
    "memory_dumps/heap-leak-317578-20261215T132245_930694Z.snapshot"
)

# Load existing snapshot
snapshot = tracemalloc.Snapshot.load(snapshot_file)

# Get top 20 memory allocation locations
stats = snapshot.statistics("lineno")

print("\n========== TOP 20 MEMORY ALLOCATIONS ==========\n")

for index, stat in enumerate(stats[:20], start=1):
    print(f"\n{index}. {stat.traceback}")
    print(f"   Memory allocated: {stat.size / 1024:.2f} KB")
    print(f"   Number of objects: {stat.count}")
    print(f"   Average size: {stat.size / stat.count:.2f} bytes")
