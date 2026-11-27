"""第 3.7 课 · 检索评估：BM25 vs 向量 vs 混合（RRF），用同一批标注问题比较。

为什么不能只凭感觉：
  "向量检索更先进"是错的。精确编号、专有名词、代码，BM25 往往更准；
  同义改写、口语化提问，向量更好。所以生产上常见的是**混合检索**。

运行（本地计算，不花钱）：
  source .venv/bin/activate
  python3 lessons/3.7-RAG评估/examples/retrieval_eval.py

指标：
  hit@1 / hit@3  —— 正确文档有没有进前 1 / 前 3
  MRR            —— 正确文档排名倒数的平均（越接近 1 越好）
"""

from __future__ import annotations

import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402

from _shared.embeddings import embed  # noqa: E402

DOCS: dict[str, str] = {
    "refund": "退款将在 3 个工作日内原路返回。",
    "change": "改签手续费为票价的 10%。",
    "invoice": "电子发票可在订单页申请，1 个工作日内开出。",
    "warranty-1042": "SKU-1042 的保修期为 24 个月。",
    "warranty-2087": "SKU-2087 的保修期为 12 个月。",
    "points": "会员积分每消费 1 元累计 1 分。",
    "baggage": "行李超重每公斤收取 50 元。",
    "wheelchair": "轮椅服务请到地面服务柜台办理。",
    "infant": "婴儿票不占座，需成人陪同。",
    "delay": "航班延误超过 4 小时可申请全额退款。",
    "refund-diff": "改签后可申请退还差价，3 个工作日到账。",
    "invoice-fix": "发票抬头错误可在订单页申请重开。",
}

# (问题, 正确文档 id)
CASES: list[tuple[str, str]] = [
    ("钱什么时候退回来？", "refund"),
    ("SKU-1042 保修多久？", "warranty-1042"),
    ("SKU-2087 保修多久？", "warranty-2087"),
    ("改签收多少手续费？", "change"),
    ("发票怎么开？", "invoice"),
    ("发票抬头错了怎么办？", "invoice-fix"),
    ("带婴儿坐飞机要买票吗？", "infant"),
    ("行李超重怎么收费？", "baggage"),
    ("航班延误多久能全额退？", "delay"),
    ("积分怎么算？", "points"),
]

K1, B = 1.5, 0.75


def tokenize(text: str) -> list[str]:
    """中文没有空格：用字符二元组代替分词，足够做教学对比。"""
    return [text[i:i + 2] for i in range(len(text) - 1)]


def bm25_rank(query: str, k: int = 5) -> list[str]:
    ids = list(DOCS)
    corpus = [tokenize(DOCS[doc_id]) for doc_id in ids]
    lengths = [len(tokens) for tokens in corpus]
    average = sum(lengths) / len(lengths)
    doc_freq: Counter[str] = Counter()
    for tokens in corpus:
        doc_freq.update(set(tokens))

    query_tokens = tokenize(query)
    scores = []
    for doc_id, tokens, length in zip(ids, corpus, lengths):
        counts = Counter(tokens)
        score = 0.0
        for term in query_tokens:
            if term not in counts:
                continue
            df = doc_freq[term]
            idf = math.log(1 + (len(ids) - df + 0.5) / (df + 0.5))
            tf = counts[term]
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / average))
        scores.append((doc_id, score))
    scores.sort(key=lambda item: (-item[1], item[0]))
    return [doc_id for doc_id, score in scores[:k] if score > 0]


def vector_rank(query: str, k: int = 5) -> list[str]:
    ids = list(DOCS)
    matrix = embed([DOCS[doc_id] for doc_id in ids])
    scores = matrix @ embed([query], is_query=True)[0]
    order = np.argsort(-scores)[:k]
    return [ids[i] for i in order]


def rrf(rankings: list[list[str]], offset: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, 1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (offset + rank)
    return sorted(scores, key=lambda doc_id: (-scores[doc_id], doc_id))


def hit_at(ranked: list[str], gold: str, k: int) -> bool:
    return gold in ranked[:k]


def mrr(ranked: list[str], gold: str) -> float:
    return 1.0 / (ranked.index(gold) + 1) if gold in ranked else 0.0


def evaluate(name: str, ranking_fn) -> dict[str, float]:
    hits1 = hits3 = 0
    total_mrr = 0.0
    print(f"\n{name}")
    for question, gold in CASES:
        ranked = ranking_fn(question, 5)
        h1, h3 = hit_at(ranked, gold, 1), hit_at(ranked, gold, 3)
        hits1 += h1
        hits3 += h3
        total_mrr += mrr(ranked, gold)
        mark = "✅" if h1 else ("🟡" if h3 else "❌")
        print(f"  {mark} {question:<22} top1={ranked[0] if ranked else '-':<14} 期望={gold}")
    return {"hit@1": hits1 / len(CASES), "hit@3": hits3 / len(CASES),
            "mrr": total_mrr / len(CASES)}


def main() -> None:
    configs = {
        "BM25（关键词）": bm25_rank,
        "向量（语义）": vector_rank,
        "混合（RRF）": lambda q, k: rrf([bm25_rank(q, 10), vector_rank(q, 10)])[:k],
    }
    results = {name: evaluate(name, fn) for name, fn in configs.items()}

    print(f"\n{'方法':<16}{'hit@1':>8}{'hit@3':>8}{'MRR':>8}")
    print("-" * 40)
    for name, result in results.items():
        print(f"{name:<16}{result['hit@1']:>8.2f}{result['hit@3']:>8.2f}{result['mrr']:>8.3f}")

    print("\n读法（请对照上面的逐条结果，不要照搬结论）：")
    print("  · 本例中向量 1.00、BM25 0.80。BM25 唯一漏掉的是「钱什么时候退回来」——")
    print("    口语化提问和文档没有共同字符二元组，关键词检索无从下手。")
    print("  · BM25 的主场（精确编号、罕见专名、超长文档）在小而干净的语料上体现不出来；")
    print("    换成几万条真实文档，再测一次，结论可能反过来。")
    print("  · 混合检索本例与向量打平，却多一路计算 —— 没有证据就不要加组件。")
    print("  · 10 条样本结论不稳定，真实项目至少几十条，并留独立测试集。")


if __name__ == "__main__":
    main()
