"""真实 API 示例：发起一次非流式 DeepSeek Chat Completions 调用。

运行会产生少量 API 消耗：
  source .venv/bin/activate
  python3 lessons/2.1-Chat-Completions完整用法/examples/deepseek_chat_complete.py
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")


def extract_completion(data: Any) -> dict[str, Any]:
    try:
        choice = data["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError("上游响应缺少 choices[0].message.content") from error

    if not isinstance(content, str) or not content.strip():
        raise ValueError("上游返回的 content 为空或类型错误")
    usage = data.get("usage", {})
    if not isinstance(usage, dict):
        raise ValueError("上游返回的 usage 类型错误")
    return {
        "content": content,
        "finish_reason": choice.get("finish_reason"),
        "usage": usage,
    }


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY；请在项目根目录 .env 中配置后重试。")

    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "你是一个简洁的 AI 助手，回答不超过两句话。"},
            {"role": "user", "content": "用一句话解释什么是 RAG。"},
        ],
        "temperature": 0.3,
        "max_tokens": 20,
        "stream": False,
    }

    with httpx.Client(timeout=60) as client:
        response = client.post(
            f"{BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=body,
        )
        response.raise_for_status()

    result = extract_completion(response.json())
    print("回答：", result["content"])
    print("finish_reason：", result["finish_reason"])
    print("usage：", result["usage"])
    if result["finish_reason"] == "length":
        print("警告：回答可能被 max_tokens 截断。")


if __name__ == "__main__":
    main()
