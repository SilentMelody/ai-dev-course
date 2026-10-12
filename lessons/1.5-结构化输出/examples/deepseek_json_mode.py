"""真实 API 示例：用 DeepSeek JSON mode 抽取订单信息。

运行会产生少量 API 消耗：
  source .venv/bin/activate
  python3 lessons/1.5-结构化输出/examples/deepseek_json_mode.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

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
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY；请在项目根目录 .env 中配置后重试。")

    body = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": """你是订单信息抽取器。只输出一个 JSON 对象，不要 Markdown 或解释。
字段必须恰好为 order_id、intent、amount、needs_human、confidence。
intent 只能为 refund、logistics、product、other。
amount 必须是非负数字或 null；needs_human 是布尔值；confidence 是 0 到 1 的数字。""",
            },
            {
                "role": "user",
                "content": "订单 A102 已退款 199 元，用户投诉到账太慢，请尽快处理。",
            },
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "max_tokens": 180,
        "stream": False,
    }

    with httpx.Client(timeout=60) as client:
        response = client.post(
            f"{BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=body,
        )
        response.raise_for_status()

    content = response.json()["choices"][0]["message"]["content"]
    print("模型原始输出：", content)
    try:
        data = json.loads(content)
        validate_order(data)
    except (json.JSONDecodeError, ValueError) as error:
        raise SystemExit(f"结构化输出未通过本地校验：{error}") from error
    print("\n解析并校验通过：", data)


if __name__ == "__main__":
    main()
