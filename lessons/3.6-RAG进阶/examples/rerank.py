"""第 3.6 课 · 真实 LLM rerank：值得多花一次调用吗？先测量。

为什么需要 rerank：
  embedding 对"否定、数字、版本、时间"不敏感。
  「退款不会原路返回」和「退款原路返回」向量几乎一样，
  但它们对用户是相反的答案。embedding 负责"召回"，rerank 负责"排序"。

但要先破除一个假设：rerank 不是万能的。
  · 小规模、干净的语料上，embedding 的 top1 往往已经对了，rerank 没有提升；
  · LLM 自己也不擅长否定和数字；
  · 它的价值在大候选集、跨域、噪声多的真实检索里，而且必须用评估集验证。

本示例的价值是给你一套**可复用的测量方法**，而不是承诺一个必然的提升。

运行（5 次小请求）：
  source .venv/bin/activate
  python3 lessons/3.6-RAG进阶/examples/rerank.py

输出里重点看：vector top1 错了几条，rerank 之后对了几条。
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _shared.embeddings import embed  # noqa: E402

load_dotenv()

# 每对文档在向量空间里非常接近，差别只在否定词 / 数字 / 版本。
DOCS: dict[str, str] = {
    "refund-old": "退款说明（2023 旧版）：退款将在 7 个工作日内处理。",
    "refund-new": "退款说明（2024 新版）：退款原路返回，预计 3 个工作日到账。",
    "refund-no": "退款不会原路返回，将退回账户余额。",
    "refund-yes": "退款将原路返回至付款账户。",
    "change-standard": "标准票改签费率为票价的 10%。",
    "change-special": "特价票改签费率为票价的 50%。",
}

# (问题, 正确文档 id)
CASES = [
    ("现在退款多久到账？", "refund-new"),
    ("退款会原路返回吗？", "refund-yes"),
    ("特价票改签要收多少手续费？", "change-special"),
    ("标准票改签多少钱？", "change-standard"),
    ("退款是退到余额吗？", "refund-no"),
]


def vector_hits(query: str, k: int = 4) -> list[tuple[str, str, float]]:
    ids = list(DOCS)
    matrix = embed(list(DOCS.values()))
    scores = matrix @ embed([query], is_query=True)[0]
    order = scores.argsort()[::-1][:k]
    return [(ids[i], DOCS[ids[i]], round(float(scores[i]), 3)) for i in order]


def complete(messages: list[dict[str, str]]) -> str:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
              "messages": messages, "temperature": 0,
              "response_format": {"type": "json_object"}, "max_tokens": 200},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"].get("content") or "{}"


RERANK_SYSTEM = (
    "你是检索结果评分器。给每条资料打 0-10 分，判断它能否**直接且正确**回答用户问题。"
    "注意三类陷阱：否定词（资料说'不能'而问题问'能'，给 0-2 分）、"
    "数字与版本（旧版本、不同费率，给低分）、时间（过期政策给低分）。"
    "只输出 JSON：{\"scores\": {\"id1\": 9, \"id2\": 2}}，必须覆盖所有给定 id。"
)


def llm_rerank(query: str, hits: list[tuple[str, str, float]], ask=complete) -> list[str]:
    listing = "\n".join(f"[{doc_id}] {text}" for doc_id, text, _ in hits)
    raw = ask([
        {"role": "system", "content": RERANK_SYSTEM},
        {"role": "user", "content": f"问题：{query}\n\n资料：\n{listing}"},
    ])
    allowed = [doc_id for doc_id, _, _ in hits]
    try:
        scores = json.loads(raw).get("scores", {})
    except (json.JSONDecodeError, AttributeError):
        scores = {}
    if not isinstance(scores, dict):
        scores = {}
    # 只接受给定 id 的数字分数；缺失的按原顺序排在后面（分数视为 -1）。
    valid = {doc_id: float(value) for doc_id, value in scores.items()
             if doc_id in allowed and isinstance(value, (int, float))}
    ranked = sorted(allowed, key=lambda doc_id: (-valid.get(doc_id, -1.0), allowed.index(doc_id)))
    return ranked


def main() -> None:
    before = after = 0
    print(f"{'问题':<22}{'vector top1':<16}{'rerank top1':<16}{'正确'}")
    print("-" * 70)
    for question, gold in CASES:
        hits = vector_hits(question)
        order = llm_rerank(question, hits)
        vector_top = hits[0][0]
        rerank_top = order[0]
        before += vector_top == gold
        after += rerank_top == gold
        print(f"{question:<22}{vector_top:<16}{rerank_top:<16}{'✅' if rerank_top == gold else '❌'}")

    print(f"\ntop-1 正确率：vector {before}/{len(CASES)} → rerank {after}/{len(CASES)}")
    if after == before:
        print("本次没有提升 —— 这不是 bug。候选只有 4 条、语料干净，embedding 已经够用；")
        print("在真实项目里，要用几十条带标注的问题去测，才知道 rerank 值不值这次调用。")
    print("\n注意：")
    print("  1. rerank 只能重排已召回的候选；召回里没有的文档，rerank 救不回来。")
    print("  2. 多一次模型调用 = 多一次延迟和费用，只在 top1 精度重要时值得。")
    print("  3. 候选数越多 rerank 越慢（上下文变长），一般 10~20 条封顶。")


if __name__ == "__main__":
    main()
