"""第 3.3 课练习：一个最小向量库（upsert / 过滤查询 / 删除）。

真实项目用 Chroma、Qdrant、pgvector，但它们要解决的语义就是这三件事：
  1. 写入要幂等（同一 id 重复写入不产生副本）
  2. 查询要能过滤（租户、权限、类型），否则必然越权
  3. 阈值与 top-k 决定"召回"和"噪声"的平衡

完成三个 任务 后运行：
  python3 lessons/3.3-向量数据库/answers/practice.py
"""

from __future__ import annotations

import copy
import math
from typing import Any


def unit_vector(vector: list[float]) -> list[float]:
    if not isinstance(vector, list) or not vector or any(
        type(value) not in (float, int) or (type(value) is float and not math.isfinite(value))
        for value in vector
    ):
        raise ValueError("需要非空的有限数值向量")
    scale = max(map(abs, vector))
    if scale == 0:
        # 本题向量库允许存放零向量，约定与它的相似度为 0。
        return [0.0] * len(vector)
    scaled = [value / scale for value in vector]
    norm = math.hypot(*scaled)
    return [value / norm for value in scaled]


def matches(metadata: dict, where: dict | None) -> bool:
    return all(key in metadata and metadata[key] == value for key, value in (where or {}).items())


class VectorStore:
    def __init__(self) -> None:
        self._records: dict[str, dict[str, Any]] = {}

    # -------------------------------------------------------------- 任务 1
    def upsert(self, items: list[dict[str, Any]]) -> int:
        """插入或更新一批记录，返回写入条数。

        每条 item 形如：
          {"id": "a-refund", "vector": [0.1, ...], "document": "...", "metadata": {...}}

        要求：
        - id 必须是非空字符串，且同一批里不能重复；否则 ValueError。
        - vector 必须是非空、元素为有限数的列表；否则 ValueError。
        - 所有向量的维度必须一致（与库中已有向量也一致）；否则 ValueError。
        - metadata 必须是字典（缺省为 {}）。
        - 同一 id 重复写入 = 覆盖旧记录（保留原插入位置），不得产生副本。
        - 深拷贝存储：调用方之后修改传入的 vector/metadata 不能影响库内数据。
        - 任何一条非法时**整批不写入**（要么全成功，要么全失败）。
        """
        if not isinstance(items, list):
            raise ValueError("items 必须是列表")
        staged = {}
        existing = next(iter(self._records.values()), None)
        dimension = len(existing["vector"]) if existing else None
        for item in items:
            doc_id = item.get("id") if isinstance(item, dict) else None
            if not isinstance(doc_id, str) or not doc_id.strip() or doc_id in staged:
                raise ValueError("空 ID 或批内 ID 重复")
            vector = unit_vector(item.get("vector"))
            metadata = item.get("metadata", {})
            if not isinstance(metadata, dict) or "document" not in item:
                raise ValueError("缺少正文或 metadata 无效")
            if dimension is not None and len(vector) != dimension:
                raise ValueError("向量维度不一致")
            dimension = len(vector)
            staged[doc_id] = {**copy.deepcopy(item), "vector": vector, "metadata": copy.deepcopy(metadata)}
        self._records.update(staged)
        return len(staged)

    # -------------------------------------------------------------- 任务 2
    def query(self, vector: list[float], k: int = 3, where: dict[str, Any] | None = None,
              min_score: float | None = None) -> list[dict[str, Any]]:
        """按余弦相似度检索，返回 [{"id","document","metadata","score"}, ...]。

        要求：
        - vector 必须非空、元素有限，且维度与库一致；否则 ValueError。
        - k 必须是非负整数（bool 不算）；k == 0 返回 []。
        - where 是"元数据精确匹配"过滤：所有键值都要相等才入选。
        - min_score 不为 None 时，只返回 score >= min_score 的记录。
        - 按 score 降序；score 相同时按 id 升序。
        - 返回的 metadata 必须是深拷贝。
        """
        direction = unit_vector(vector)
        existing = next(iter(self._records.values()), None)
        if existing and len(direction) != len(existing["vector"]):
            raise ValueError("查询向量维度不一致")
        if type(k) is not int or k < 0 or (where is not None and not isinstance(where, dict)):
            raise ValueError("查询参数无效")
        result = []
        for doc_id, item in self._records.items():
            if not matches(item["metadata"], where):
                continue
            score = max(-1.0, min(1.0, math.fsum(a * b for a, b in zip(direction, item["vector"]))))
            if min_score is None or score >= min_score:
                result.append({"id": doc_id, "document": item["document"], "metadata": copy.deepcopy(item["metadata"]), "score": score})
        return sorted(result, key=lambda item: (-item["score"], item["id"]))[:k]

    # -------------------------------------------------------------- 任务 3
    def delete(self, ids: list[str] | None = None,
               where: dict[str, Any] | None = None) -> int:
        """按 id 或元数据删除，返回实际删除条数。

        要求：
        - ids 与 where 必须**恰好提供一个**；否则 ValueError。
        - ids 中不存在或重复的 id 静默跳过。
        - where 匹配所有键值相等的记录。
        - 空 ids 删除 0 条；空 where 匹配所有记录（与验收断言一致）。
        """
        if (ids is None) == (where is None) or (where is not None and not isinstance(where, dict)):
            raise ValueError("必须提供 ids 或 where 中的一项")
        if ids is not None:
            if not isinstance(ids, list) or any(not isinstance(doc_id, str) for doc_id in ids):
                raise ValueError("ids 必须是字符串列表")
            selected = [doc_id for doc_id in dict.fromkeys(ids) if doc_id in self._records]
        else:
            selected = [doc_id for doc_id, item in self._records.items() if matches(item["metadata"], where)]
        for doc_id in selected:
            del self._records[doc_id]
        return len(selected)


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    store = VectorStore()
    items = [
        {"id": "a-refund", "vector": [1.0, 0.0], "document": "退款原路返回",
         "metadata": {"tenant": "a", "kind": "refund"}},
        {"id": "a-invoice", "vector": [0.6, 0.8], "document": "发票在订单页申请",
         "metadata": {"tenant": "a", "kind": "invoice"}},
        {"id": "b-refund", "vector": [1.0, 0.0], "document": "B 公司退款政策",
         "metadata": {"tenant": "b", "kind": "refund"}},
    ]
    assert store.upsert(items) == 3
    assert store.upsert(items) == 3, "重复 upsert 不产生副本"

    # 深拷贝
    items[0]["metadata"]["tenant"] = "hacked"
    items[0]["vector"][0] = 99.0
    top = store.query([1.0, 0.0], k=1)
    assert top[0]["metadata"]["tenant"] == "a" and top[0]["score"] == 1.0

    # 合并副本
    store.upsert([{"id": "a-refund", "vector": [1.0, 0.0], "document": "新版退款",
                   "metadata": {"tenant": "a", "kind": "refund"}}])
    assert store.query([1.0, 0.0], k=10)[0]["document"] == "新版退款"
    assert len(store.query([1.0, 0.0], k=10)) == 3

    # 排序与并列
    ranked = store.query([1.0, 0.0], k=3)
    assert [row["id"] for row in ranked] == ["a-refund", "b-refund", "a-invoice"], ranked
    assert ranked[0]["score"] == ranked[1]["score"] and ranked[0]["id"] < ranked[1]["id"]

    # 过滤 + 阈值
    filtered = store.query([1.0, 0.0], k=3, where={"tenant": "a"})
    assert {row["id"] for row in filtered} == {"a-refund", "a-invoice"}
    assert filtered[0]["score"] > filtered[1]["score"]
    assert [row["id"] for row in store.query([1.0, 0.0], min_score=0.99)] == ["a-refund", "b-refund"]
    assert store.query([1.0, 0.0], k=0) == []

    # 各种非法输入
    for bad in (
        [{"id": "", "vector": [1.0], "document": "x", "metadata": {}}],
        [{"id": "x", "vector": [], "document": "x", "metadata": {}}],
        [{"id": "x", "vector": [math.nan], "document": "x", "metadata": {}}],
        [{"id": "x", "vector": [1.0], "document": "x", "metadata": "no"}],
        [{"id": "x", "vector": [1.0], "document": "x", "metadata": {}},
         {"id": "x", "vector": [1.0], "document": "y", "metadata": {}}],
        [{"id": "y", "vector": [1.0, 2.0, 3.0], "document": "y", "metadata": {}}],
    ):
        before = len(store.query([1.0, 0.0], k=100))
        try:
            store.upsert(bad)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")
        assert len(store.query([1.0, 0.0], k=100)) == before, "失败时整批不得写入"

    for bad_k in (-1, 1.5, True):
        try:
            store.query([1.0, 0.0], k=bad_k)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 k 应拒绝：{bad_k!r}")
    try:
        store.query([1.0], k=1)
    except ValueError:
        pass
    else:
        raise AssertionError("维度不一致应拒绝")

    # 删除
    assert store.delete(ids=["a-invoice", "nope", "a-invoice"]) == 1
    assert store.delete(where={"tenant": "b"}) == 1
    assert store.delete(ids=[]) == 0
    assert store.delete(where={}) == 1
    assert store.query([1.0, 0.0], k=10) == []
    for kwargs in ({}, {"ids": ["x"], "where": {}}):
        try:
            store.delete(**kwargs)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{kwargs}")

    print("验收通过 ✅")
