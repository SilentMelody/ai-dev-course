"""第 3.2 课 · 用「命中率 + 上下文成本」比较切分策略。

切分好坏不看"块数均不均"，看两件事：
  1. 拿问题去检索，能不能命中含答案的块（hit@1 / hit@3）
  2. 命中所需要的上下文有多长（越长 = 越贵、越容易干扰模型）

单跳问题三者往往打平；**跨段问题**才拉开差距：固定窗口因为块大，
经常"碰巧"一次带回两段答案，但代价是上下文更长、噪声更多。

运行（本地 embedding，不花钱）：
  source .venv/bin/activate
  python3 lessons/3.2-文本切分/examples/evaluate_chunking.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402

from _shared.embeddings import embed  # noqa: E402
from chunking import SAMPLE_DOC, STRATEGIES  # noqa: E402

# (问题, 必须出现的全部关键词)。多个关键词 = 需要跨段信息的难题。
CASES: list[tuple[str, list[str]]] = [
    ("特价票退票要扣多少钱？", ["20%"]),
    ("第三方支付退款多久到账？", ["5 个工作日"]),
    ("改签手续费怎么算？", ["10%"]),
    ("开专用发票需要填写什么？", ["纳税人识别号"]),
    ("无成人陪伴儿童怎么申请？", ["48 小时"]),
    ("轮椅服务在哪里办理？", ["地面服务柜台"]),
    # 跨段：答案分散在「改签」和「退票」两节
    ("改签之后又想退票，手续费一共怎么算？", ["10%", "20%"]),
    # 跨段：答案分散在「特殊旅客」两段
    ("带孩子坐飞机，婴儿票和轮椅怎么安排？", ["婴儿票", "轮椅"]),
]

TOP_K = 3


def evaluate(chunks: list[str]) -> dict[str, float]:
    if not chunks:
        return {"hit@1": 0.0, "hit@3": 0.0, "chunks": 0, "avg": 0.0, "ctx": 0.0}
    matrix = embed(chunks)
    hit1 = hit3 = 0
    context_chars = 0
    print(f"    {'问题':<30}{'top1':<6}{'top3':<6}上下文")
    for question, keywords in CASES:
        scores = matrix @ embed([question], is_query=True)[0]
        order = np.argsort(-scores)[:TOP_K]
        top = [chunks[index] for index in order]
        ok1 = all(any(key in chunk for chunk in top[:1]) for key in keywords)
        ok3 = all(any(key in chunk for chunk in top) for key in keywords)
        hit1 += ok1
        hit3 += ok3
        context_chars += sum(len(chunk) for chunk in top)
        print(f"    {question[:28]:<30}{'✅' if ok1 else '❌':<6}"
              f"{'✅' if ok3 else '❌':<6}{sum(len(c) for c in top)} 字")
    return {
        "hit@1": hit1 / len(CASES),
        "hit@3": hit3 / len(CASES),
        "chunks": len(chunks),
        "avg": sum(len(chunk) for chunk in chunks) / len(chunks),
        "ctx": context_chars / len(CASES),
    }


def main() -> None:
    results = {}
    for name, strategy in STRATEGIES.items():
        print(f"\n{name}")
        results[name] = evaluate(strategy(SAMPLE_DOC))

    print(f"\n{'策略':<22}{'块数':>6}{'平均字数':>10}{'hit@1':>8}{'hit@3':>8}{'每次上下文':>12}")
    print("-" * 68)
    for name, result in results.items():
        print(f"{name:<22}{result['chunks']:>6}{result['avg']:>10.0f}"
              f"{result['hit@1']:>8.2f}{result['hit@3']:>8.2f}{result['ctx']:>10.0f} 字")

    print("\n怎么读这张表：")
    print("  · hit@1 掉、hit@3 不掉 → 答案还在上下文里，只是排序差 → 上 rerank（3.6）")
    print("  · hit@3 也掉 → 切分把答案切碎或切丢了 → 换切分策略")
    print("  · 命中率打平比上下文长度 → 短的更好（更便宜、干扰更少）")
    print("  · 只有 8 个问题，结论不稳定；真实项目至少几十条，且要留测试集")


if __name__ == "__main__":
    main()
