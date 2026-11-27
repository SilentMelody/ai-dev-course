"""0.3 题 2：实现带历史的命令行流式聊天。"""

import json
import os
from collections.abc import Iterator

import httpx
from dotenv import load_dotenv


def stream_reply(messages: list[dict[str, str]]) -> Iterator[str]:
    """提供一次请求的 SSE 增量，供你编写聊天循环。"""
    load_dotenv()
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
    with httpx.stream(
        "POST",
        f"{base_url}/chat/completions",
        json={"model": model, "messages": messages, "stream": True},
        headers={"Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}"},
        timeout=60,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            data = line[len("data: "):]
            if data == "[DONE]":
                return
            chunk = json.loads(data)
            choices = chunk.get("choices", [])
            if choices:
                text = choices[0]["delta"].get("content")
                if text:
                    yield text


def main() -> None:
    # TODO 题 2。用 input 循环接收问题，使用 stream_reply 获取增量，保存每轮历史。
    raise NotImplementedError("请完成题 2 的命令行聊天循环")


if __name__ == "__main__":
    main()
