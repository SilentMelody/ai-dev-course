from time import perf_counter


def publish(store, run_id, version):
    start = perf_counter()
    key = (run_id, version)
    known = key in store
    result = store.setdefault(key, f"article-{len(store) + 1}")
    return {"run_id": run_id, "node": "publish", "status": "reused" if known else "ok",
            "artifact": result, "elapsed_ms": round((perf_counter() - start) * 1000, 3)}


if __name__ == "__main__":
    store = {}
    for version in (1, 1, 2):
        print(publish(store, "run-1", version))
    assert len(store) == 2
