"""第 3.7 课练习：检索评估指标。

评估最容易错的三件事：
  1. 分母算错（把"会拒答的样本"混进召回率，或重复计数）
  2. k 与去重不一致（同一文档出现两次，hit@3 其实只看了 2 篇）
  3. 只报平均分，不保留失败样本 —— 无法定位、无法复现

完成三个 任务 后运行：
  python3 lessons/3.7-RAG评估/answers/practice.py
"""

from __future__ import annotations

from typing import Callable


# ------------------------------------------------------------------ 任务 1
def dedupe(ranked: list[str]) -> list[str]:
    """按首次出现去重，返回新列表；元素必须是非空字符串，否则 ValueError。"""
    if not isinstance(ranked, list) or any(not isinstance(doc, str) or not doc.strip() for doc in ranked):
        raise ValueError("排名必须是非空 ID 的列表")
    return list(dict.fromkeys(ranked))


# ------------------------------------------------------------------ 任务 2
def score_one(gold: set[str], ranked: list[str], k: int) -> dict[str, float | None]:
    """对单条样本算 hit@k / recall@k / reciprocal rank。

    要求：
    - k 必须是非负整数；gold 必须是字符串集合；否则 ValueError。
    - ranked 先 dedupe，再截取前 k 条。
    - gold 为空 → 返回 {"hit": None, "recall": None, "rr": None}（不参与平均）。
    - hit：前 k 条里是否出现任意 gold（0/1）。
    - recall：前 k 条命中的 gold 数 / |gold|。
    - rr：第一个命中的 gold 的排名倒数（1-based）；没有命中为 0。
    - 返回值保留 4 位小数。
    """
    if type(k) is not int or k < 0 or not isinstance(gold, set) or any(not isinstance(doc, str) for doc in gold):
        raise ValueError("gold 或 k 无效")
    matches = [i for i, doc in enumerate(dedupe(ranked)[:k], 1) if doc in gold]
    if not gold:
        return {"hit": None, "recall": None, "rr": None}
    return {
        "hit": float(bool(matches)), "recall": round(len(matches) / len(gold), 4),
        "rr": round(1 / matches[0], 4) if matches else 0.0,
    }


# ------------------------------------------------------------------ 任务 3
def evaluate(cases: list[tuple[set[str], list[str]]], k: int = 3) -> dict[str, object]:
    """聚合评估，返回 {"n", "hit@k", "recall@k", "mrr", "misses"}。

    要求：
    - cases 为空 → ValueError。
    - 分母 n 只统计 gold 非空的样本。
    - hit@k / recall@k / mrr 是这些样本的平均值，保留 4 位小数。
    - misses：hit 为 0 的样本下标（按 cases 原下标，升序）。
    - n 为 0（全是没有 gold 的样本）→ ValueError。
    """
    scores, misses = [], []
    for i, (gold, ranked) in enumerate(cases):
        score = score_one(gold, ranked, k)
        if score["hit"] is None:
            continue
        scores.append(score)
        if score["hit"] == 0:
            misses.append(i)
    n = len(scores)
    if not n:
        raise ValueError("没有带正确文档标注的样本")
    return {
        "n": n,
        "hit@k": round(sum(row["hit"] for row in scores) / n, 4),
        "recall@k": round(sum(row["recall"] for row in scores) / n, 4),
        "mrr": round(sum(row["rr"] for row in scores) / n, 4),
        "misses": misses,
    }


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- dedupe
    assert dedupe(["a", "b", "a", "c"]) == ["a", "b", "c"]
    assert dedupe([]) == []
    for bad in (["a", ""], ["a", 1]):
        try:
            dedupe(bad)  # type: ignore[list-item]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- score_one
    first = score_one({"a", "b"}, ["x", "a", "a", "b"], 3)
    assert first == {"hit": 1.0, "recall": 1.0, "rr": 0.5}, first
    assert score_one({"a"}, ["x", "a"], 1) == {"hit": 0.0, "recall": 0.0, "rr": 0.0}
    assert score_one({"a"}, ["x", "a"], 2)["rr"] == 0.5
    assert score_one(set(), ["a"], 1) == {"hit": None, "recall": None, "rr": None}
    assert score_one({"z"}, [], 3) == {"hit": 0.0, "recall": 0.0, "rr": 0.0}
    for bad_k in (-1, 1.5, True):
        try:
            score_one({"a"}, ["a"], bad_k)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 k：{bad_k!r}")

    # ---------- evaluate
    cases = [
        ({"a"}, ["a", "b"]),          # hit, rr=1
        ({"b"}, ["x", "b"]),          # hit@3, rr=0.5
        ({"c"}, ["x", "y", "z"]),     # miss
        (set(), ["anything"]),        # 不参与平均
    ]
    result = evaluate(cases, k=3)
    assert result["n"] == 3
    assert result["hit@k"] == 0.6667, result
    assert result["recall@k"] == 0.6667
    assert abs(result["mrr"] - (1 + 0.5 + 0) / 3) < 1e-4
    assert result["misses"] == [2]

    try:
        evaluate([], k=3)
    except ValueError:
        pass
    else:
        raise AssertionError("空用例应拒绝")
    try:
        evaluate([(set(), ["a"])], k=3)
    except ValueError:
        pass
    else:
        raise AssertionError("没有可用样本应拒绝")

    print("验收通过 ✅")
