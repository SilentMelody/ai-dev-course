"""真实 API 示例：流式读取 DeepSeek Chat Completions，并检查 [DONE]。

运行会产生少量 API 消耗：
  source .venv/bin/activate
  python3 lessons/2.2-流式输出/examples/deepseek_stream_complete.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY；请在项目根目录 .env 中配置后重试。")

    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "你是简洁的 AI 助手，回答不超过两句话。"},
            {"role": "user", "content": "用两句话解释流式输出为什么体验更好。"},
        ],
        "temperature": 0.3,
        "max_tokens": 160,
        "stream": True,
    }

    text = ""
    finish_reason = None
    saw_done = False
    with httpx.stream(
        "POST",
        f"{BASE_URL.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json=body,
        timeout=60,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            payload = line[6:].strip()
            if payload == "[DONE]":
                saw_done = True
                break
            try:
                chunk = json.loads(payload)
                choice = chunk["choices"][0]
                delta = choice["delta"].get("content") or ""
            except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
                raise SystemExit(f"无法解析流式 chunk：{error}") from error

            if not isinstance(delta, str):
                raise SystemExit("delta.content 类型错误")
            text += delta
            print(delta, end="", flush=True)
            finish_reason = choice.get("finish_reason") or finish_reason

    print(f"\n\nfinish_reason：{finish_reason}")
    print(f"收到 [DONE]：{saw_done}")
    if not saw_done:
        raise SystemExit("流在 [DONE] 前结束，结果不能视为完整。")
    if finish_reason == "length":
        print("警告：回答可能被 max_tokens 截断。")


if __name__ == "__main__":
    main()
