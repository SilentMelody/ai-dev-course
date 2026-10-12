"""真实 API 示例：观察多轮 messages 如何传给 DeepSeek。

运行会产生少量 API 消耗：
  source .venv/bin/activate
  python3 lessons/1.3-消息结构与角色/examples/deepseek_multi_turn.py
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")


def call_model(messages: list[dict[str, str]], api_key: str) -> str:
    body = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0.3,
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
        return response.json()["choices"][0]["message"]["content"]


def ask(messages: list[dict[str, str]], user_input: str, api_key: str) -> None:
    messages.append({"role": "user", "content": user_input})
    answer = call_model(messages, api_key)
    messages.append({"role": "assistant", "content": answer})

    print(f"\n用户：{user_input}")
    print(f"助手：{answer}")


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY；请在项目根目录 .env 中配置后重试。")

    messages = [
        {
            "role": "system",
            "content": "你是简洁的旅行助手，只给出可执行建议，每次不超过三句话。",
        }
    ]

    ask(messages, "帮我安排上海两日亲子游。", api_key)
    ask(messages, "如果第二天下雨，应该怎么调整？", api_key)

    print("\n第二轮结束后的完整 messages：")
    for index, message in enumerate(messages, start=1):
        print(f"{index}. {message['role']}: {message['content']}")


if __name__ == "__main__":
    main()
