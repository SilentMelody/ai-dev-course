"""第 3.6 课练习：混合检索（RRF）与 rerank 结果校验。

真实 RAG 的"进阶"通常不是换更贵的模型，而是这三个工程点：
  1. 多路召回融合（关键词 + 向量），用 RRF 而不是拍脑袋加权
  2. 模型 rerank 的输出不可信，要校验、去重、补全
  3. 重排后保持稳定顺序，前端引用不能错位

完成三个 任务 后运行：
  python3 lessons/3.6-RAG进阶/answers/practice.py
"""

from __future__ import annotations

import json
from typing import Any

# (doc_id, text, score)
Hit = tuple[str, str, float]


# ------------------------------------------------------------------ 任务 1
def reciprocal_rank_fusion(rankings: list[list[str]], offset: int = 60) -> list[tuple[str, float]]:
    """RRF：把多路排序融合成一个，返回 [(doc_id, score), ...] 按分降序。

    公式：score(doc) = Σ 1 / (offset + rank)，rank 从 1 开始。
    要求：
    - offset 必须是正整数；rankings 必须是列表的列表，元素是非空字符串；
      否则 ValueError（空列表 [] 合法，返回 []）。
    - 同一路排序里重复出现的 doc 只计第一次（后面的忽略）。
    - 分数相同时按 doc_id 升序。
    - 浮点结果保留 6 位小数，保证可复现。
    """
    if type(offset) is not int or offset <= 0 or not isinstance(rankings, list):
        raise ValueError("offset 或 rankings 无效")
    scores = {}
    for ranking in rankings:
        if not isinstance(ranking, list) or any(not isinstance(doc, str) or not doc.strip() for doc in ranking):
            raise ValueError("每路排名必须是文档 ID 列表")
        seen = set()
        for rank, doc in enumerate(ranking, 1):
            if doc not in seen:
                scores[doc] = scores.get(doc, 0.0) + 1 / (offset + rank)
                seen.add(doc)
    return [(doc, round(score, 6)) for doc, score in sorted(scores.items(), key=lambda row: (-row[1], row[0]))]


# ------------------------------------------------------------------ 任务 2
def parse_ranking(raw: Any, allowed: list[str]) -> list[str]:
    """解析并校验模型返回的 rerank 结果。

    输入形如 '{"ranking": ["a", "b"]}'。
    要求：
    - raw 不是字符串、不是合法 JSON、不是对象、ranking 不是列表 → ValueError。
    - 只保留在 allowed 中的字符串 id；去重（保序）。
    - 把 allowed 中没被排到的 id 按原顺序追加到末尾。
    - 不修改 allowed。
    """
    if not isinstance(raw, str):
        raise ValueError("排名必须来自 JSON 字符串")
    data = json.loads(raw)
    ranked = data.get("ranking") if isinstance(data, dict) else None
    if not isinstance(ranked, list):
        raise ValueError("ranking 必须是列表")
    allowed_ids = set(allowed)
    selected = [doc for doc in ranked if isinstance(doc, str) and doc in allowed_ids]
    return list(dict.fromkeys([*selected, *allowed]))


# ------------------------------------------------------------------ 任务 3
def apply_ranking(hits: list[Hit], order: list[str]) -> list[Hit]:
    """按 order 重排 hits，返回新列表。

    要求：
    - order 中不在 hits 里的 id 忽略。
    - order 中重复的 id 只取第一次。
    - hits 中未被 order 覆盖的，按原相对顺序追加到末尾。
    - 不修改 hits。
    """
    positions = {doc: i for i, doc in enumerate(dict.fromkeys(order))}
    return sorted(hits, key=lambda hit: positions.get(hit[0], len(positions)))


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- RRF
    fused = reciprocal_rank_fusion([["b", "c"], ["a", "c"]])
    assert [doc_id for doc_id, _ in fused] == ["c", "a", "b"], fused
    assert fused[0][1] == round(2 / 62, 6)
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[]]) == []
    assert [doc_id for doc_id, _ in reciprocal_rank_fusion([["b", "b", "k"], ["k", "x"]])] \
        == ["k", "b", "x"], "同一路重复只算一次"
    assert reciprocal_rank_fusion([["b", "a"], ["a", "b"]])[0][1] \
        == reciprocal_rank_fusion([["b", "a"], ["a", "b"]])[1][1], "对称时同分"
    assert [doc_id for doc_id, _ in reciprocal_rank_fusion([["b", "a"], ["a", "b"]])] == ["a", "b"], \
        "同分按 id 升序"

    for bad in (0, -1, 1.5, True):
        try:
            reciprocal_rank_fusion([["a"]], offset=bad)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 offset：{bad!r}")
    for bad_rank in ([["a", 1]], [[""]], ["a"]):
        try:
            reciprocal_rank_fusion(bad_rank)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_rank}")

    # ---------- parse_ranking
    allowed = ["a", "b", "c"]
    assert parse_ranking(json.dumps({"ranking": ["c", "c", "x"]}), allowed) == ["c", "a", "b"]
    assert parse_ranking(json.dumps({"ranking": []}), allowed) == allowed
    assert allowed == ["a", "b", "c"], "不得修改 allowed"
    for bad in ("not json", json.dumps([1]), json.dumps({"ranking": "a"}),
                json.dumps({"other": []}), None):
        try:
            parse_ranking(bad, allowed)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- apply_ranking
    hits: list[Hit] = [("a", "A", 0.9), ("b", "B", 0.8), ("c", "C", 0.7)]
    reordered = apply_ranking(hits, ["c", "zzz", "c", "a"])
    assert [row[0] for row in reordered] == ["c", "a", "b"], reordered
    assert apply_ranking(hits, []) == hits
    assert hits[0][0] == "a", "不得修改输入"
    assert reordered[0] is hits[2], "应复用原元组而不是重建"

    print("验收通过 ✅")
