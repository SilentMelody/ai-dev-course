"""1.2 编程练习：比较生成参数。

运行：
  python3 lessons/1.2-生成参数/exercise/compare_params.py

这个练习不调用真实模型，只模拟采样阶段。
"""

from __future__ import annotations

import math
import random
from collections import Counter


CANDIDATES = [
    ("稳", 0.34),
    ("准", 0.24),
    ("快", 0.16),
    ("新", 0.10),
    ("巧", 0.06),
    ("野", 0.04),
    ("怪", 0.03),
    ("梦", 0.03),
]


def normalize(items: list[tuple[str, float]]) -> list[tuple[str, float]]:
    total = sum(prob for _, prob in items)
    return [(token, prob / total) for token, prob in items]


def apply_temperature(
    candidates: list[tuple[str, float]],
    temperature: float,
) -> list[tuple[str, float]]:
    """TODO 题 1：实现 temperature 调整。

    提示：
    - temperature <= 0 时，直接返回最高概率 token，概率为 1.0
    - 否则对每个概率做 prob ** (1 / temperature)，再 normalize
    """

    if temperature <= 0:
        token, _ = max(candidates, key=lambda item: item[1])
        return [(token, 1.0)]
    else:
        return normalize([(token, prob ** (1 / temperature)) for token, prob in candidates])


def apply_top_p(
    candidates: list[tuple[str, float]],
    top_p: float,
) -> list[tuple[str, float]]:
    """TODO 题 1：实现 top_p 截断。

    提示：
    - 按概率从高到低排序
    - 保留累计概率达到 top_p 为止的候选
    - 最后 normalize
    """

    if top_p >= 1:
        return candidates
    kept_candidates = []
    cumulative_prob = 0
    for token, prob in sorted(candidates, key=lambda item: item[1], reverse=True):
        cumulative_prob += prob
        kept_candidates.append((token, prob))
        if cumulative_prob >= top_p:
            break
    return normalize(kept_candidates)


def sample_once(
    rng: random.Random,
    temperature: float,
    top_p: float,
) -> str:
    distribution = apply_temperature(CANDIDATES, temperature)
    distribution = apply_top_p(distribution, top_p)
    tokens = [token for token, _ in distribution]
    weights = [prob for _, prob in distribution]
    return rng.choices(tokens, weights=weights, k=1)[0]


def run_case(name: str, temperature: float, top_p: float, seed: int = 42) -> None:
    rng = random.Random(seed)
    outputs = [
        sample_once(rng, temperature=temperature, top_p=top_p)
        for _ in range(20)
    ]
    counts = Counter(outputs)

    print(f"\n--- {name} ---")
    print(f"temperature={temperature}, top_p={top_p}, seed={seed}")
    print("输出：", " ".join(outputs))
    print("统计：", dict(counts.most_common()))


def apply_stop(text: str, stops: list[str]) -> str:
    """TODO 题 2：遇到任意 stop 字符串就截断。

    例子：
      apply_stop("第一句。第二句。", ["。"]) -> "第一句"
    """

    for stop in stops:
        if stop in text:
            return text[:text.index(stop)]
    return text


def main() -> None:
    # TODO 题 1：取消注释并观察三组分布差异。
    # run_case("低温", temperature=0.2, top_p=1.0)
    # run_case("高温", temperature=1.4, top_p=1.0)
    run_case("低 top_p", temperature=0.8, top_p=0.55)

    # TODO 题 2：实现 apply_stop 后，观察为什么 stop=["。"] 很容易过早截断中文回答。
    text = "第一句说明参数作用。第二句说明风险。第三句给出建议。"
    print("\nstop 示例：")
    print("原文：", text)
    print("截断：", apply_stop(text, ["。"]))


if __name__ == "__main__":
    main()

