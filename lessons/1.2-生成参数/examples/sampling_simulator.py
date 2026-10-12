"""本地采样模拟器：观察 temperature 和 top_p 如何影响候选选择。

这不是 LLM，只模拟「模型已经给出候选 token 概率后，采样器怎么选」。
"""

from __future__ import annotations

import math
import random
from collections import Counter


CANDIDATES = [
    ("苹果", 0.36),
    ("香蕉", 0.22),
    ("咖啡", 0.12),
    ("键盘", 0.08),
    ("月亮", 0.06),
    ("火车", 0.05),
    ("像素", 0.04),
    ("海风", 0.03),
    ("量子", 0.02),
    ("薄荷", 0.02),
]


def normalize(items: list[tuple[str, float]]) -> list[tuple[str, float]]:
    total = sum(prob for _, prob in items)
    return [(token, prob / total) for token, prob in items]


def apply_temperature(
    candidates: list[tuple[str, float]],
    temperature: float,
) -> list[tuple[str, float]]:
    if temperature <= 0:
        best = max(candidates, key=lambda item: item[1])
        return [(best[0], 1.0)]

    adjusted = [
        (token, math.pow(prob, 1.0 / temperature))
        for token, prob in candidates
    ]
    return normalize(adjusted)


def apply_top_p(
    candidates: list[tuple[str, float]],
    top_p: float,
) -> list[tuple[str, float]]:
    if top_p >= 1:
        return candidates

    kept: list[tuple[str, float]] = []
    cumulative = 0.0
    for token, prob in sorted(candidates, key=lambda item: item[1], reverse=True):
        kept.append((token, prob))
        cumulative += prob
        if cumulative >= top_p:
            break
    return normalize(kept)


def sample_once(
    rng: random.Random,
    candidates: list[tuple[str, float]],
    temperature: float,
    top_p: float,
) -> str:
    distribution = apply_temperature(candidates, temperature)
    distribution = apply_top_p(distribution, top_p)
    tokens = [token for token, _ in distribution]
    weights = [prob for _, prob in distribution]
    return rng.choices(tokens, weights=weights, k=1)[0]


def run_case(name: str, temperature: float, top_p: float, seed: int = 7) -> None:
    rng = random.Random(seed)
    outputs = [
        sample_once(rng, CANDIDATES, temperature=temperature, top_p=top_p)
        for _ in range(50)
    ]
    counts = Counter(outputs)

    print(f"\n--- {name} ---")
    print(f"temperature={temperature}, top_p={top_p}, seed={seed}")
    print("前 20 次：", " ".join(outputs[:20]))
    print("统计：")
    for token, count in counts.most_common():
        print(f"  {token:<4} {count:>2}")


def main() -> None:
    print("原始候选概率：")
    for token, prob in CANDIDATES:
        print(f"  {token:<4} {prob:.2f}")

    run_case("低温：更稳定", temperature=0.2, top_p=1.0)
    run_case("中温：有变化", temperature=0.8, top_p=1.0)
    run_case("高温：更发散", temperature=1.4, top_p=1.0)
    run_case("低 top_p：候选被收窄", temperature=0.8, top_p=0.6)


if __name__ == "__main__":
    main()

