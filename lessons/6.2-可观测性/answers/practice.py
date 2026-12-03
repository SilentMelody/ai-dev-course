"""第 6.2 课练习：链路追踪的三个构件。

  1. Span：一次操作（检索、模型调用、工具）的开始/结束/状态/耗时
  2. Tree：按 parent_id 还原调用树（前端要画它，排障要用它）
  3. Cost：按用量汇总 token 与费用（成本异常的第一现场）

完成三个 任务 后运行：
  python3 lessons/6.2-可观测性/answers/practice.py
"""

from __future__ import annotations

import math
import time
import uuid
from graphlib import CycleError, TopologicalSorter
from typing import Any, Callable


class Span:
    """上下文管理器：with Span(...) as span: ... 自动记录耗时与状态。"""

    def __init__(self, trace_id: str, name: str, parent_id: str | None = None,
                 clock: Callable[[], float] = time.perf_counter) -> None:
        if any(not isinstance(value, str) or not value.strip() for value in (trace_id, name)):
            raise ValueError("trace_id 和 name 必须为非空字符串")
        self.id = uuid.uuid4().hex
        self.trace_id = trace_id
        self.name = name
        self.parent_id = parent_id
        self._clock = clock
        self._started = 0.0
        self.status = "pending"
        self.elapsed_ms = 0.0

    def __enter__(self) -> "Span":
        self._started = self._clock()
        self.status = "running"
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.elapsed_ms = round((self._clock() - self._started) * 1000, 3)
        self.status = "error" if exc_type is not None else "ok"
        return False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "trace_id": self.trace_id, "parent_id": self.parent_id,
            "name": self.name, "status": self.status, "elapsed_ms": self.elapsed_ms,
        }


# ------------------------------------------------------------------ 任务 2
def build_tree(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """把扁平的 span 列表还原成树，返回根节点列表（不修改输入）。

    规则：
    - 每个 span 必须有非空 id 与 trace_id；重复 id → ValueError。
    - parent_id 为 None 或指向不存在的 span 时，视为根。
    - 每个节点输出 {"id","name","trace_id","status","elapsed_ms","children"}，
      多余字段丢弃（比如模型原文）。
    - 子节点保持输入中的相对顺序；根节点同理。
    """
    nodes, parents = {}, {}
    for span in spans:
        if not isinstance(span, dict):
            raise ValueError("节点必须为字典")
        key, trace = span.get("id"), span.get("trace_id")
        if (not isinstance(key, str) or not key.strip() or key in nodes
            or not isinstance(trace, str) or not trace.strip()):
            raise ValueError("节点 ID、轨迹 ID 无效或重复")
        nodes[key] = {field: span.get(field) for field in ("id", "name", "trace_id", "status", "elapsed_ms")}
        nodes[key]["children"] = []
        parents[key] = span.get("parent_id")
    try:
        TopologicalSorter({key: [parent] if parent in nodes else [] for key, parent in parents.items()}).prepare()
    except CycleError as exc:
        raise ValueError("父节点有环") from exc
    roots = []
    for key, node in nodes.items():
        parent = parents[key]
        if parent in nodes:
            nodes[parent]["children"].append(node)
        else:
            roots.append(node)
    return roots


# ------------------------------------------------------------------ 任务 3
def cost_summary(spans: list[dict[str, Any]], price_in_per_m: float,
                 price_out_per_m: float) -> dict[str, Any]:
    """汇总 token 与费用。

    span 里可能有 {"input_tokens": int, "output_tokens": int}，缺失视为 0。
    返回 {"input_tokens","output_tokens","total_tokens","cost"}：
    - cost = input * price_in / 1e6 + output * price_out / 1e6，保留 6 位小数。
    - 非数字/负数 token、负单价 → ValueError。
    """
    rates = (price_in_per_m, price_out_per_m)
    if any(type(rate) not in (int, float) or not math.isfinite(rate) or rate < 0 for rate in rates):
        raise ValueError("费率必须为有限非负数")
    totals = {"input_tokens": 0, "output_tokens": 0}
    for span in spans:
        for key in totals:
            value = span.get(key, 0)
            if type(value) is not int or value < 0:
                raise ValueError("token 数必须为非负整数")
            totals[key] += value
    input_tokens, output_tokens = totals.values()
    cost = (input_tokens * price_in_per_m + output_tokens * price_out_per_m) / 1_000_000
    return {**totals, "total_tokens": input_tokens + output_tokens, "cost": round(cost, 6)}


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    now = [0.0]
    span = Span("t1", "retrieve", clock=lambda: now[0])
    with span as active:
        now[0] = 0.03
    record = span.to_dict()
    assert record["name"] == "retrieve" and record["status"] == "ok"
    assert record["elapsed_ms"] == 30.0
    assert record["id"] == active.id and record["trace_id"] == "t1"
    assert record["parent_id"] is None
    assert isinstance(record["id"], str) and len(record["id"]) >= 8

    now[0] = 0.0
    failed = Span("t1", "tool", parent_id=record["id"], clock=lambda: now[0])
    try:
        with failed:
            now[0] = 0.01
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert failed.to_dict()["status"] == "error"
    assert failed.to_dict()["elapsed_ms"] == 10.0

    for bad in (("", "x"), ("t", "")):
        try:
            Span(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- build_tree
    spans = [record, failed.to_dict(), {"id": "s3", "trace_id": "t1", "name": "complete",
                                        "parent_id": None, "status": "ok", "elapsed_ms": 5,
                                        "reasoning": "不该出现"}]
    tree = build_tree(spans)
    assert [node["id"] for node in tree] == [record["id"], "s3"]
    assert [child["id"] for child in tree[0]["children"]] == [failed.to_dict()["id"]]
    assert "reasoning" not in tree[1], "白名单之外的字段要丢弃"
    assert spans[2]["reasoning"] == "不该出现", "不得修改输入"

    orphan = build_tree([{"id": "x", "trace_id": "t", "name": "x", "parent_id": "missing",
                          "status": "ok", "elapsed_ms": 1}])
    assert len(orphan) == 1 and orphan[0]["children"] == []

    for bad_spans in ([{"id": "", "trace_id": "t"}],
                      [{"id": "a", "trace_id": "t"}, {"id": "a", "trace_id": "t"}]):
        try:
            build_tree(bad_spans)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_spans}")

    # ---------- cost_summary
    summary = cost_summary([
        {"input_tokens": 1000, "output_tokens": 500},
        {"input_tokens": 2000, "output_tokens": 0},
        {"name": "no-tokens"},
    ], 0.5, 2.0)
    # 3000 * 0.5 / 1e6 + 500 * 2 / 1e6 = 0.0015 + 0.001 = 0.0025
    assert summary == {"input_tokens": 3000, "output_tokens": 500,
                       "total_tokens": 3500, "cost": 0.0025}
    assert cost_summary([], 1, 1)["cost"] == 0.0

    for bad in ([{"input_tokens": -1}], [{"output_tokens": "x"}], [{"input_tokens": True}]):
        try:
            cost_summary(bad, 1, 1)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    print("验收通过 ✅")
