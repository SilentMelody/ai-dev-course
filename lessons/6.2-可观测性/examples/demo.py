from contextlib import contextmanager
from time import perf_counter
from uuid import uuid4


@contextmanager
def span(events, trace_id, name, parent_id=None):
    node = {"trace_id": trace_id, "id": uuid4().hex, "parent_id": parent_id, "name": name}
    start = perf_counter()
    try:
        yield node
        node["status"] = "ok"
    except Exception:
        node["status"] = "error"
        raise
    finally:
        node["elapsed_ms"] = round((perf_counter() - start) * 1000, 3)
        events.append(node)


if __name__ == "__main__":
    events = []
    trace_id = uuid4().hex
    with span(events, trace_id, "request") as root:
        with span(events, trace_id, "retrieve", root["id"]) as retrieval:
            retrieval["chunks"] = 2
        with span(events, trace_id, "complete", root["id"]) as completion:
            completion.update(input_tokens=120, output_tokens=32, cost_microunits=50)
    print(*events, sep="\n")
