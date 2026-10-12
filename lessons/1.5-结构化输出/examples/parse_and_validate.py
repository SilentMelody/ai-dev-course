"""本地示例：区分 JSON 解析成功与业务校验通过。"""

from __future__ import annotations

import json
from typing import Any


ALLOWED_INTENTS = {"refund", "logistics", "product", "other"}
REQUIRED_FIELDS = {"order_id", "intent", "amount", "needs_human", "confidence"}


def validate_order(data: Any) -> None:
    if not isinstance(data, dict) or set(data) != REQUIRED_FIELDS:
        raise ValueError("字段必须与订单契约完全一致")
    if not isinstance(data["order_id"], str) or not data["order_id"].strip():
        raise ValueError("order_id 必须是非空字符串")
    if data["intent"] not in ALLOWED_INTENTS:
        raise ValueError("intent 不在允许范围")

    amount = data["amount"]
    if amount is not None and (isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount < 0):
        raise ValueError("amount 必须是非负数字或 null")
    if not isinstance(data["needs_human"], bool):
        raise ValueError("needs_human 必须是布尔值")

    confidence = data["confidence"]
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        raise ValueError("confidence 必须在 0 到 1 之间")


def main() -> None:
    outputs = [
        ("正确", '{"order_id":"A102","intent":"refund","amount":199,"needs_human":true,"confidence":0.95}'),
        ("合法 JSON，但类型错误", '{"order_id":"A102","intent":"refund","amount":"199","needs_human":true,"confidence":0.95}'),
        ("不是 JSON", '订单 A102 可能需要退款'),
    ]

    for title, content in outputs:
        print(f"\n=== {title} ===")
        try:
            data = json.loads(content)
            print("JSON 解析：通过")
            validate_order(data)
            print("业务校验：通过")
        except (json.JSONDecodeError, ValueError) as error:
            print(f"失败：{error}")


if __name__ == "__main__":
    main()
