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

    raise NotImplementedError("请完成 build_grounded_prompt")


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
    raise NotImplementedError("请完成 validate_grounded_response")


def parse_grounded_json(content: str, sources: SourceMap) -> dict[str, Any]:
    """TODO 题 3：解析并验证模型 JSON 输出。

要求：
    - content 必须为非空字符串，否则抛 ValueError。
    - 用 json.loads 解析，并将 JSONDecodeError 转为 ValueError。
    - 调用 validate_grounded_response；成功后返回解析对象。
    """

    raise NotImplementedError("请完成 parse_grounded_json")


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
