"""真实 API 示例：通过 DeepSeek Chat Completions 完成工具调用闭环。

运行会产生少量 API 消耗，天气工具只返回固定的教学样例：
  source .venv/bin/activate
  python3 lessons/2.3-Function-Calling/examples/deepseek_tool_call.py
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

from tool_call_demo import run_tool_loop


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY；请在项目根目录 .env 中配置后重试。")

    messages = [
        {"role": "system", "content": "你是简洁的助手。计算和天气查询使用工具；天气仅是教学样例，回答时必须说明。"},
        {"role": "user", "content": "请查询 Shanghai 的示例天气，并用工具计算 12 + 30。"},
    ]

    with httpx.Client(timeout=60) as client:
        def request_completion(body: dict[str, Any]) -> dict[str, Any]:
            response = client.post(
                f"{BASE_URL.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": MODEL, "temperature": 0.3, "max_tokens": 600, **body},
            )
            response.raise_for_status()
            return response.json()

        result = run_tool_loop(messages, request_completion, max_rounds=4)

    print("模型请求次数：", result["model_calls"])
    print("最终回答：", result["content"])


if __name__ == "__main__":
    main()
