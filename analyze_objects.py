
import gc
from collections import defaultdict
from pympler import asizeof


def analyze_classes():

    gc.collect()

    class_memory = defaultdict(
        lambda: {"count": 0, "memory": 0}
    )

    for obj in gc.get_objects():

        cls = type(obj)

        # Only application classes
        if cls.__module__.startswith("app"):
            try:
                name = f"{cls.__module__}.{cls.__name__}"

                class_memory[name]["count"] += 1
                class_memory[name]["memory"] += asizeof.asizeof(obj)

            except Exception:
                continue

    results = sorted(
        class_memory.items(),
        key=lambda item: item[1]["memory"],
        reverse=True
    )

    print("\n========== APPLICATION CLASS MEMORY ==========")

    for name, data in results[:20]:

        print(f"\nClass: {name}")
        print(f"Object Count: {data['count']}")
        print(f"Memory: {data['memory'] / 1024:.2f} KB")
