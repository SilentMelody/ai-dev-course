"""1.5 编程练习：定义、解析并校验订单抽取的结构化输出。

运行：
  python3 lessons/1.5-结构化输出/exercise/order_contract.py

这个练习不调用真实模型，只处理模拟的模型 JSON 输出。
"""

from __future__ import annotations

import json
from typing import Any


ALLOWED_INTENTS = {"refund", "logistics", "product", "other"}
REQUIRED_FIELDS = {"order_id", "intent", "amount", "needs_human", "confidence"}


def build_order_schema() -> dict[str, Any]:
    """TODO 题 1：返回订单抽取的 JSON Schema。

要求：
    - 顶层是 object，properties 包含 REQUIRED_FIELDS 的五个字段。
    - order_id 是 string，intent 是带 ALLOWED_INTENTS 的 string enum。
    - amount 是 number 或 null，needs_human 是 boolean。
    - confidence 是 minimum=0、maximum=1 的 number。
    - required 包含所有字段，additionalProperties 为 False。
    """

    raise NotImplementedError("请完成 build_order_schema")


def validate_order(data: Any) -> None:
    """TODO 题 2：校验订单数据，不合格时抛 ValueError。

要求：
    - data 必须是字典，字段集合必须与 REQUIRED_FIELDS 完全一致。
    - order_id 必须是非空字符串；intent 必须在 ALLOWED_INTENTS。
    - amount 必须为非负数字或 None；bool 不能当作数字。
    - needs_human 必须是 bool。
    - confidence 必须为 0 到 1 的数字；bool 不能当作数字。
    """

    raise NotImplementedError("请完成 validate_order")


def parse_order_json(content: str) -> dict[str, Any]:
    """TODO 题 3：解析并校验模型输出。

要求：
    - content 必须是非空字符串，否则抛 ValueError。
    - 用 json.loads 解析；JSONDecodeError 统一转换成 ValueError。
    - 调用 validate_order(data)，成功后返回 data。
    """

    raise NotImplementedError("请完成 parse_order_json")


def main() -> None:
    content = (
        '{"order_id":"A102","intent":"refund","amount":199,'
        '"needs_human":true,"confidence":0.95}'
    )
    schema = build_order_schema()
    data = parse_order_json(content)

    print("Schema 的字段：", list(schema["properties"]))
    print("解析结果：", data)

    assert schema["additionalProperties"] is False
    assert schema["properties"]["intent"]["enum"] == sorted(ALLOWED_INTENTS)
    assert data["intent"] == "refund"
    print("\n验收通过：schema、解析和业务校验均成功。")


if __name__ == "__main__":
    main()
