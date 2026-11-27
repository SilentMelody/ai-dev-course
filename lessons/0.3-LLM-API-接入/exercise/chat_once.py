"""0.3 题 1：把非流式请求改造成中英互译助手。"""

import os
from typing import Any

import httpx
from dotenv import load_dotenv


def build_request(text: str, model: str) -> dict[str, Any]:
    # TODO 题 1。构造互译助手的 system 和 user 消息，使用非流式响应。
    raise NotImplementedError("请完成题 1 的 build_request")


def print_translation(response: dict[str, Any]) -> None:
    # TODO 题 1。读取并打印译文和 token 用量。
    raise NotImplementedError("请完成题 1 的 print_translation")


def main() -> None:
    load_dotenv()
    model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
    body = build_request("今天天气很好，我们去公园散步吧。", model)
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    response = httpx.post(
        f"{base_url}/chat/completions",
        json=body,
        headers={"Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}"},
        timeout=60,
    )
    response.raise_for_status()
    print_translation(response.json())


if __name__ == "__main__":
    main()
