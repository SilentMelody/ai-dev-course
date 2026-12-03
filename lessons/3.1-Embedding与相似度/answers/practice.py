"""第 3.1 课练习：向量相似度的三个基本操作。

不调用模型，用人工向量复算，确保你理解每一步在算什么。

完成三个 任务 后运行：
  python3 lessons/3.1-Embedding与相似度/answers/practice.py
"""

from __future__ import annotations

import math
from typing import Sequence


# ------------------------------------------------------------------ 任务 1
def normalize(vector: Sequence[float]) -> list[float]:
    """L2 归一化，返回新列表。

    要求：
    - 输入必须是非空、元素全为有限数的序列；否则 ValueError。
    - 零向量（范数为 0）没有方向，抛 ValueError。
    - 返回长度与输入相同的新列表（浮点），不得修改输入。
    - 归一化后范数应为 1（允许 1e-9 误差）。
    """
    if not isinstance(vector, Sequence) or not vector or any(
        type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)) for value in vector
    ):
        raise ValueError("向量必须包含有限数值")
    scale = max(map(abs, vector))
    if scale == 0:
        raise ValueError("零向量没有方向")
    scaled = [value / scale for value in vector]
    norm = math.hypot(*scaled)
    return [value / norm for value in scaled]


# ------------------------------------------------------------------ 任务 2
def cosine(left: Sequence[float], right: Sequence[float]) -> float:
    """余弦相似度，返回 [-1, 1] 的浮点数。

    要求：
    - 任一为空、维度不一致、含非有限数 → ValueError。
    - 任一为零向量 → ValueError。
    - 用归一化后的点积实现（或等价公式），结果裁剪到 [-1, 1] 防止浮点误差。
    """
    a, b = normalize(left), normalize(right)
    if len(a) != len(b):
        raise ValueError("向量维度不同")
    return max(-1.0, min(1.0, math.fsum(x * y for x, y in zip(a, b))))


# ------------------------------------------------------------------ 任务 3
def rank(query: Sequence[float], documents: list[Sequence[float]],
         k: int = 3) -> list[tuple[int, float]]:
    """返回 [(文档下标, 相似度), ...]，按相似度降序，最多 k 条。

    要求：
    - k 必须是非负整数（bool 不算），否则 ValueError。
    - k == 0 返回空列表；k 大于文档数时返回全部。
    - 相似度相同时按下标升序（稳定排序），保证结果可复现。
    - 不修改 query 和 documents。
    """
    if type(k) is not int or k < 0:
        raise ValueError("k 必须是非负整数")
    if not k:
        return []
    scores = [(i, cosine(query, doc)) for i, doc in enumerate(documents)]
    return sorted(scores, key=lambda item: (-item[1], item[0]))[:k]


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- normalize
    unit = normalize([3.0, 4.0])
    assert unit == [0.6, 0.8], unit
    assert abs(math.hypot(*unit) - 1.0) < 1e-9
    original = [3.0, 4.0]
    normalize(original)
    assert original == [3.0, 4.0], "不得修改输入"

    for bad in ([], [0.0, 0.0], [1.0, math.nan], [1.0, math.inf]):
        try:
            normalize(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- cosine
    assert abs(cosine([1.0, 0.0], [1.0, 0.0]) - 1.0) < 1e-12
    assert abs(cosine([1.0, 0.0], [0.0, 1.0])) < 1e-12
    assert abs(cosine([1.0, 0.0], [-1.0, 0.0]) + 1.0) < 1e-12
    assert abs(cosine([2.0, 0.0], [5.0, 0.0]) - 1.0) < 1e-12, "缩放不影响余弦"
    for left, right in (([], [1.0]), ([1.0], [1.0, 2.0]), ([0.0], [1.0]),
                        ([1.0, math.nan], [1.0, 2.0])):
        try:
            cosine(left, right)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{left} {right}")

    # ---------- rank
    query = [1.0, 0.0]
    docs = [[1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, 0.0]]
    ranked = rank(query, docs, k=3)
    assert len(ranked) == 3
    assert ranked[0][0] == 0 and ranked[1][0] == 3, "同分按下标升序"
    assert abs(ranked[0][1] - 1.0) < 1e-12
    assert rank(query, docs, k=0) == []
    assert len(rank(query, docs, k=10)) == len(docs)
    for bad_k in (-1, 1.5, True):
        try:
            rank(query, docs, k=bad_k)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 k 应拒绝：{bad_k!r}")

    print("验收通过 ✅")
