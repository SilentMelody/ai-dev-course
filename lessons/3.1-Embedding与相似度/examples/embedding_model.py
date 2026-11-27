"""第 3.1 课 · 真实中文 embedding：语义相似度 vs 字面重合。

运行（首次会自动下载约 100MB 的 ONNX 模型，之后走缓存）：
  source .venv/bin/activate
  python3 lessons/3.1-Embedding与相似度/examples/embedding_model.py

国内网络下载模型：
  export HF_ENDPOINT=https://hf-mirror.com

观察重点：下面 4 个查询里，"字面重合"几乎全错，而 embedding 能靠语义找对。
这就是 RAG 必须用向量而不是关键词检索的原因。
"""

from __future__ import annotations

import sys
from pathlib import Path

# 让 lessons/_shared 可导入
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _shared.embeddings import embed  # noqa: E402

DOCS = [
    "退票成功后，退款原路返回，预计 3 个工作日到账。",
    "改签需在起飞前 2 小时完成，手续费为票价的 10%。",
    "电子发票可在订单页申请，1 个工作日内开出。",
    "办公地点位于园区南门，访客需在前台登记。",
]

# (查询, 正确文档下标)
CASES = [
    ("钱什么时候能退回来？", 0),
    ("改签要扣多少钱？", 1),
    ("发票在哪里开？", 2),
    ("公司地址在哪儿？", 3),
]


def lexical_overlap(query: str, document: str) -> float:
    """字面基线：字符二元组 Jaccard。用来对比"关键词检索"的局限。"""
    q = {query[i:i + 2] for i in range(len(query) - 1)}
    d = {document[i:i + 2] for i in range(len(document) - 1)}
    return len(q & d) / len(q | d) if q | d else 0.0


def main() -> None:
    doc_vectors = embed(DOCS)
    semantic_hits = 0

    for query, expected in CASES:
        semantic = (doc_vectors @ embed([query], is_query=True)[0]).tolist()
        lexical = [lexical_overlap(query, doc) for doc in DOCS]

        semantic_top = max(range(len(DOCS)), key=lambda i: semantic[i])
        semantic_hits += semantic_top == expected

        print(f"\n查询：{query}")
        print(f"  语义 top1：{DOCS[semantic_top][:20]}…  ({semantic[semantic_top]:.3f}) "
              f"{'✓' if semantic_top == expected else '✗'}")
        if max(lexical) == 0:
            print("  字面 top1：无命中（所有文档与查询没有共同字符二元组）")
        else:
            lexical_top = max(range(len(DOCS)), key=lambda i: lexical[i])
            print(f"  字面 top1：{DOCS[lexical_top][:20]}…  ({lexical[lexical_top]:.3f}) "
                  f"{'✓' if lexical_top == expected else '✗'}")

    lexical_hits = 0
    for query, expected in CASES:
        scores = [lexical_overlap(query, doc) for doc in DOCS]
        if max(scores) > 0 and max(range(len(DOCS)), key=lambda i: scores[i]) == expected:
            lexical_hits += 1
    print(f"\n模型：{doc_vectors.shape[1]} 维")
    print(f"top-1 命中：语义 {semantic_hits}/{len(CASES)}，字面 {lexical_hits}/{len(CASES)}")
    print("注意：embedding 表达的是「语义相近」，不是「事实正确」。")
    print("      把第 1 条改成「退款不会原路返回」，它依然会排在最前面。")


if __name__ == "__main__":
    main()
