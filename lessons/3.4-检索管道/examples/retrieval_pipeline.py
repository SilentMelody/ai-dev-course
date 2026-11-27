"""第 3.4 课 · 真实检索管道：embed → 索引 → 查询 → top-k → 上下文。

和 3.2/3.3 的分工：
  3.2 决定"切成什么样"，3.3 决定"存在哪里"，本课把两者串成一条可调参的管道。

运行（本地模型，不花钱）：
  source .venv/bin/activate
  python3 lessons/3.4-检索管道/examples/retrieval_pipeline.py
  python3 lessons/3.4-检索管道/examples/retrieval_pipeline.py "发票怎么开"

三个可调参数及其影响：
  k          太大 → 噪声多、贵；太小 → 多意图问题缺证据
  min_score  太高 → 漏召回；太低 → 无关内容进上下文，诱导模型幻觉
  切分        见 3.2，本课假设已经切好
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402

from _shared.embeddings import embed  # noqa: E402

# 真实项目里这些来自数据库；这里用固定 id，保证引用可追溯。
DOCUMENTS: dict[str, str] = {
    "kb-refund": "退票成功后，退款将原路返回，预计 3 个工作日到账。",
    "kb-change": "改签需在起飞前 2 小时完成，手续费为票价的 10%。",
    "kb-invoice": "电子发票可在订单页申请，1 个工作日内开出。",
    "kb-ticket": "补票失败时，请在订单页提交工单，客服会在 24 小时内处理。",
    "kb-office": "办公地点位于园区南门，访客需在前台登记。",
}


@dataclass(frozen=True)
class Hit:
    doc_id: str
    text: str
    score: float


@dataclass
class Index:
    ids: list[str]
    texts: list[str]
    matrix: np.ndarray  # [n, dim]，行已归一化

    def __len__(self) -> int:
        return len(self.ids)


def build_index(documents: dict[str, str] = DOCUMENTS) -> Index:
    """离线阶段：文档向量只算一次，之后查询不再重算。"""
    ids = list(documents)
    texts = [documents[doc_id] for doc_id in ids]
    return Index(ids=ids, texts=texts, matrix=embed(texts))


def search(query: str, index: Index, k: int = 3, min_score: float = 0.45) -> list[Hit]:
    """在线阶段：查询向量化 → 点积 → 阈值 → top-k。"""
    if type(k) is not int or k < 0:
        raise ValueError("k 必须是非负整数")
    if not 0 <= min_score <= 1:
        raise ValueError("min_score 必须在 [0, 1]")
    if len(index) == 0:
        return []

    query_vector = embed([query], is_query=True)[0]
    scores = index.matrix @ query_vector
    order = np.argsort(-scores, kind="stable")
    hits = [
        Hit(index.ids[i], index.texts[i], round(float(scores[i]), 4))
        for i in order
        if float(scores[i]) >= min_score
    ]
    return hits[:k]


def build_context(hits: list[Hit]) -> str:
    """把检索结果组装成上下文：带稳定 ID，方便模型引用、方便你校验。"""
    if not hits:
        return "（没有检索到相关资料）"
    return "\n\n".join(f"[{hit.doc_id}] {hit.text}" for hit in hits)


def main() -> None:
    index = build_index()
    questions = sys.argv[1:] or [
        "票退了钱多久到？",
        "改签要收多少手续费？能开发票吗？",
        "餐厅几点关门？",
    ]
    for question in questions:
        hits = search(question, index, k=3, min_score=0.45)
        print(f"\n问题：{question}")
        if not hits:
            print("  无命中（低于阈值）→ 应该拒答，而不是硬答")
        for hit in hits:
            print(f"  [{hit.doc_id}] {hit.score:.3f}  {hit.text}")
        print("  上下文：")
        print("  " + build_context(hits).replace("\n", "\n  "))

    # 阈值标定：正负样本都要有，否则你无法知道 0.45 是高了还是低了。
    calibration = [
        ("票退了钱多久到？", True),
        ("改签要收多少手续费？", True),
        ("发票怎么开？", True),
        ("餐厅几点关门？", False),
        ("今天天气怎么样？", False),
    ]
    print("\n阈值标定（每题的最高分）：")
    for question, answerable in calibration:
        hits = search(question, index, k=1, min_score=0.0)
        top = hits[0].score if hits else 0.0
        print(f"  {'可答  ' if answerable else '不可答'} {question:<20} {top:.3f}")
    print("  → 可答与不可答的分数有明显间隔时，阈值取在间隔中间；")
    print("  → 只有单边样本时，任何阈值都是拍脑袋。")

    print("\n调参实验：把 min_score 调到 0.6，观察多意图问题是否丢了证据。")
    print("把 k 调到 1，观察多意图问题是否少了一半答案。")


if __name__ == "__main__":
    main()
