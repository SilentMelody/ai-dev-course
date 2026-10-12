"""本地示例：验证模型回答中的引用是否可追溯。"""

from __future__ import annotations

from typing import Any


SOURCES = {
    "policy-2026-01": "退款到账通常需要 3～5 个工作日。",
    "invoice-2026-02": "电子发票可在订单完成后 30 天内申请重开。",
}


def validate_response(data: Any) -> None:
    if not isinstance(data, dict):
        raise ValueError("回答必须是对象")
    if set(data) != {"status", "answer", "citations"}:
        raise ValueError("回答字段不符合契约")
    if data["status"] not in {"answer", "insufficient_evidence"}:
        raise ValueError("status 不合法")
    if not isinstance(data["answer"], str):
        raise ValueError("answer 必须是字符串")
    if not isinstance(data["citations"], list):
        raise ValueError("citations 必须是列表")
    if data["status"] == "answer" and not data["citations"]:
        raise ValueError("回答必须带引用")
    if data["status"] == "insufficient_evidence" and data["citations"]:
        raise ValueError("信息不足时不应伪造引用")

    for citation in data["citations"]:
        if not isinstance(citation, dict) or set(citation) != {"source_id", "quote"}:
            raise ValueError("引用字段不符合契约")
        source_id = citation["source_id"]
        quote = citation["quote"]
        if source_id not in SOURCES:
            raise ValueError("引用了未知来源")
        if not isinstance(quote, str) or quote not in SOURCES[source_id]:
            raise ValueError("引文不在对应来源原文中")


def main() -> None:
    responses = [
        (
            "通过",
            {
                "status": "answer",
                "answer": "退款到账通常需要 3～5 个工作日。",
                "citations": [
                    {"source_id": "policy-2026-01", "quote": "退款到账通常需要 3～5 个工作日。"}
                ],
            },
        ),
        (
            "伪造来源",
            {
                "status": "answer",
                "answer": "退款免手续费。",
                "citations": [{"source_id": "fee-2026-01", "quote": "退款免手续费。"}],
            },
        ),
        (
            "正确拒答",
            {"status": "insufficient_evidence", "answer": "信息不足。", "citations": []},
        ),
    ]

    for title, response in responses:
        print(f"\n=== {title} ===")
        try:
            validate_response(response)
            print("验证通过")
        except ValueError as error:
            print(f"拒绝：{error}")


if __name__ == "__main__":
    main()
