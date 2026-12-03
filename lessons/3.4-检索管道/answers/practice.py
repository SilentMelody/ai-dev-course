"""第 3.4 课练习：检索管道的三个决策点。

   1. filter_hits：去重、过滤、排序、截断 —— 决定"什么进上下文"
   2. build_context：组装 —— 决定"模型看到什么、引用怎么对得上"
   3. calibrate_threshold：标定 —— 决定"什么时候该说没有资料"

完成三个 任务 后运行：
  python3 lessons/3.4-检索管道/answers/practice.py
"""

from __future__ import annotations

import math

# (doc_id, text, score)
Hit = tuple[str, str, float]


# ------------------------------------------------------------------ 任务 1
def filter_hits(hits: list[Hit], k: int = 3, min_score: float = 0.45) -> list[Hit]:
    """去重 + 阈值 + 排序 + 截断，返回新的列表。

    要求：
    - k 必须是非负整数（bool 不算），min_score 必须是 [0,1] 内的有限数；否则 ValueError。
    - 同一 doc_id 出现多次时只保留分数最高的那条。
    - 丢弃 score < min_score 的记录。
    - 按 score 降序；分数相同时按 doc_id 升序。
    - 返回最多 k 条；k == 0 返回 []。
    - 不修改输入。
    """
    if type(k) is not int or k < 0 or type(min_score) not in (int, float) or not 0 <= min_score <= 1:
        raise ValueError("检索参数无效")
    best = {}
    for hit in hits:
        doc_id, _, score = hit
        if score >= min_score and (doc_id not in best or score > best[doc_id][2]):
            best[doc_id] = hit
    return sorted(best.values(), key=lambda hit: (-hit[2], hit[0]))[:k]


# ------------------------------------------------------------------ 任务 2
def build_context(hits: list[Hit], max_chars: int = 400) -> str:
    """把命中结果拼成给模型的上下文。

    格式：每条形如 "[doc_id] text"，条目之间用 "\\n\\n" 连接。

    要求：
    - max_chars 必须是正整数，否则 ValueError。
    - hits 为空 → 抛 ValueError（"没有证据"必须由调用方显式处理）。
    - 按传入顺序整条放入，直到再加一条会超过 max_chars 为止（不切半条）。
    - 如果第一条本身就超过 max_chars：截断到 max_chars，末尾加 "…"（总长仍 <= max_chars）。
    - score 为 0 或负数的条目跳过。
    - 至少放不下任何一条时 → 抛 ValueError。
    """
    if type(max_chars) is not int or max_chars <= 0:
        raise ValueError("max_chars 必须为正整数")
    context = ""
    for doc_id, text, score in hits:
        if score <= 0:
            continue
        line = f"[{doc_id}] {text}"
        if not context and len(line) > max_chars:
            return line[:max_chars - 1] + "…"
        combined = f"{context}\n\n{line}" if context else line
        if len(combined) > max_chars:
            break
        context = combined
    if not context:
        raise ValueError("没有可用证据")
    return context


# ------------------------------------------------------------------ 任务 3
def calibrate_threshold(positive: list[float], negative: list[float]) -> float | None:
    """用正负样本的最高/最低分标定阈值。

    约定：positive 是"应该命中"的样本得分，negative 是"应该拒答"的样本得分。
    要求：
    - 两个列表都必须非空，元素必须是 [0,1] 内的有限数；否则 ValueError。
    - 若 min(positive) <= max(negative)（分数不可分），返回 None。
    - 否则返回两者中点，保留 4 位小数：(min(positive) + max(negative)) / 2。
    """
    for samples in (positive, negative):
        if not isinstance(samples, list) or not samples or any(
            type(score) not in (int, float) or not 0 <= score <= 1 for score in samples
        ):
            raise ValueError("需要合法且非空的正负样本得分")
    low, high = max(negative), min(positive)
    return round((low + high) / 2, 4) if low < high else None


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    hits: list[Hit] = [
        ("b", "B 文档", 0.80),
        ("a", "A 文档", 0.80),
        ("c", "C 文档", 0.40),
        ("b", "B 文档（旧版本，分数更低）", 0.70),
        ("d", "D 文档", 0.20),
    ]

    # 去重 + 排序 + 截断
    top = filter_hits(hits, k=2, min_score=0.5)
    assert [row[0] for row in top] == ["a", "b"], top
    assert top[1][1] == "B 文档", "同 id 应保留高分那条"
    assert len(filter_hits(hits, k=10, min_score=0.0)) == 4
    assert filter_hits(hits, k=0, min_score=0.0) == []
    assert filter_hits([], k=3, min_score=0.5) == []
    assert hits[0][0] == "b", "不得修改输入"

    for bad_k in (-1, 1.5, True):
        try:
            filter_hits(hits, k=bad_k)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 k：{bad_k!r}")
    for bad_score in (-0.1, 1.1, math.nan):
        try:
            filter_hits(hits, min_score=bad_score)
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 min_score：{bad_score!r}")

    # 上下文组装
    context = build_context([("a", "退款三天到账", 0.9), ("b", "发票一天开出", 0.8)], max_chars=100)
    assert context == "[a] 退款三天到账\n\n[b] 发票一天开出"

    truncated = build_context([("a", "x" * 50, 0.9), ("b", "y" * 50, 0.8)], max_chars=30)
    assert len(truncated) <= 30 and truncated.endswith("…"), truncated

    partial = build_context([("a", "x" * 20, 0.9), ("b", "y" * 50, 0.8)], max_chars=40)
    assert partial == "[a] " + "x" * 20, "放不下的整条要跳过，不切半条"

    for empty_or_zero in ([], [("z", "零分文档", 0.0)], [("n", "负分", -0.2)]):
        try:
            build_context(empty_or_zero, max_chars=50)
        except ValueError:
            pass
        else:
            raise AssertionError(f"没有可用证据时应抛错：{empty_or_zero}")
    try:
        build_context([("a", "x", 0.9)], max_chars=0)
    except ValueError:
        pass
    else:
        raise AssertionError("max_chars 必须为正整数")

    # 阈值标定
    assert calibrate_threshold([0.70, 0.80], [0.20, 0.40]) == 0.55
    assert calibrate_threshold([0.50], [0.60]) is None, "不可分时应返回 None"
    assert calibrate_threshold([0.55], [0.55]) is None, "相等也不可分"
    for bad in (([], [0.2]), ([0.5], []), ([1.2], [0.2]), ([0.5], [-0.1]),
                ([math.nan], [0.2])):
        try:
            calibrate_threshold(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    print("验收通过 ✅")
