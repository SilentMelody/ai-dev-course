"""1.6 编程练习：构造和验证基于证据的回答。

运行：
  python3 lessons/1.6-幻觉与限制/exercise/grounded_response.py

这个练习不调用真实模型，只处理模拟的结构化回答。
"""

from __future__ import annotations

import json
from typing import Any


SourceMap = dict[str, str]
ALLOWED_STATUSES = {"answer", "insufficient_evidence"}


def build_grounded_prompt(question: str, sources: SourceMap) -> str:
    """TODO 题 1：构造基于证据的回答提示词。

要求：
    - question 必须是非空字符串，sources 必须是非空的 {source_id: 原文}，否则抛 ValueError。
    - 用 <sources> 与 </sources> 包住来源，每条来源带 [source_id]。
    - 明确：只能依据 sources 回答；资料不足时返回 insufficient_evidence；禁止外部知识补全。
    - 规定 JSON 字段为 status、answer、citations；引用字段为 source_id、quote。
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("question 必须是非空字符串")
    if not isinstance(sources, dict) or not sources:
        raise ValueError("sources 必须是非空的 {source_id: 原文} 字典")
    if not all(
        isinstance(source_id, str) and source_id.strip()
        and isinstance(text, str) and text.strip()
        for source_id, text in sources.items()
    ):
        raise ValueError("sources 中的 source_id 和 quote 必须是非空字符串")
    sources_str = "\n".join([f"- [{source_id}] {quote}" for source_id, quote in sources.items()])
    return f"""只依据 <sources> 中资料回答问题，不要使用外部知识补全。
    资料不足时返回 insufficient_evidence；禁止外部知识补全。能回答时返回 answer，citations 至少有一项，quote 必须逐字来自对应来源。
    只输出 JSON 对象，字段恰好为 status、answer、citations；每条 citation 恰好为 source_id、quote。
    <sources>
    {sources_str}
    </sources>
    问题：{question}"""


def validate_grounded_response(data: Any, sources: SourceMap) -> None:
    """TODO 题 2：校验结构化回答和引用，不合格时抛 ValueError。

要求：
    - data 字段必须恰好为 status、answer、citations；sources 必须是非空来源字典。
    - status 必须在 ALLOWED_STATUSES；answer 是非空字符串；citations 是列表。
    - answer 状态至少一条 citation；insufficient_evidence 状态 citation 必须为空。
    - 每条 citation 必须恰好含 source_id、quote，且都是非空字符串。
    - source_id 必须在 sources；quote 必须是 sources[source_id] 的子串。
    """


    # 1. 校验 sources
    if not isinstance(sources, dict) or not sources:
        raise ValueError("sources 必须是非空字典")

    # 在 validate_grounded_response 开头，校验 sources 一次
    if not all(
        isinstance(source_id, str) and source_id.strip()
        and isinstance(text, str) and text.strip()
        for source_id, text in sources.items()
    ):
        raise ValueError("sources 的 ID 和原文必须是非空字符串")

    # 2. 校验 data 类型和字段集合
    if not isinstance(data, dict):
        raise ValueError("data 必须为字典")
    if set(data.keys()) != {"status", "answer", "citations"}:
        raise ValueError("data 的字段必须恰好为 status、answer、citations")

    status = data["status"]
    # 3. 校验 status
    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        raise ValueError(f"status 必须为 {ALLOWED_STATUSES} 之一")

    # 4. 校验 answer（所有状态均要求非空字符串）
    answer = data["answer"]
    if not isinstance(answer, str) or len(answer) == 0:
        raise ValueError("answer 必须是非空字符串")

    # 5. 校验 citations（所有状态均要求为列表）
    citations = data["citations"]
    if not isinstance(citations, list):
        raise ValueError("citations 必须为列表")

    # 6. 根据 status 做特殊校验
    if status == "answer":
        if not citations:
            raise ValueError("status 为 'answer' 时，citations 必须非空")

        for citation in citations:
            # 检查每条 citation 是否为 dict 且键集合精确
            if not isinstance(citation, dict):
                raise ValueError("每条 citation 必须为字典")
            if set(citation.keys()) != {"source_id", "quote"}:
                raise ValueError("每条 citation 必须恰好包含 'source_id' 和 'quote'")

            source_id = citation["source_id"]
            quote = citation["quote"]

            if not isinstance(source_id, str) or not source_id.strip():
                raise ValueError("source_id 必须是非空字符串")
            if not isinstance(quote, str) or not quote.strip():
                raise ValueError("quote 必须是非空字符串")

            # 检查 source_id 存在
            if source_id not in sources:
                raise ValueError(f"source_id '{source_id}' 不在 sources 中")

            # 检查 quote 是否为子串
            if quote not in sources[source_id]:
                raise ValueError(f"quote 必须是 sources['{source_id}'] 的子串")

    elif status == "insufficient_evidence":
        if citations:
            raise ValueError("status 为 'insufficient_evidence' 时，citations 必须为空")


def parse_grounded_json(content: str, sources: SourceMap) -> dict[str, Any]:
    """TODO 题 3：解析并验证模型 JSON 输出。

要求：
    - content 必须为非空字符串，否则抛 ValueError。
    - 用 json.loads 解析，并将 JSONDecodeError 转为 ValueError。
    - 调用 validate_grounded_response；成功后返回解析对象。
    """

    if not isinstance(content, str) or not content.strip():
        raise ValueError("content 必须是非空字符串")
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        raise ValueError("content 必须是有效的 JSON 字符串")
    validate_grounded_response(data, sources)
    return data


def main() -> None:
    sources = {
        "policy-2026-01": "退款到账通常需要 3～5 个工作日。",
        "invoice-2026-02": "电子发票可在订单完成后 30 天内申请重开。",
    }
    content = """{
      "status": "answer",
      "answer": "退款到账通常需要 3～5 个工作日。",
      "citations": [
        {
          "source_id": "policy-2026-01",
          "quote": "退款到账通常需要 3～5 个工作日。"
        }
      ]
    }"""

    prompt = build_grounded_prompt("退款到账需要多久？", sources)
    data = parse_grounded_json(content, sources)

    print("提示词包含 sources：", "<sources>" in prompt)
    print("解析结果：", data)
    assert data["citations"][0]["source_id"] == "policy-2026-01"
    print("\n验收通过：回答及其引用均可追溯。")


if __name__ == "__main__":
    main()
