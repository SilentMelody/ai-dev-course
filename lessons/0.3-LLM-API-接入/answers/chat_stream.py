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
    history: list[dict[str, str]] = []
    while True:
        try:
            question = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() == "exit":
            break
        if not question:
            continue
        user = {"role": "user", "content": question}
        print("助手：", end="", flush=True)
        parts = []
        try:
            for delta in stream_reply([*history, user]):
                print(delta, end="", flush=True)
                parts.append(delta)
        except httpx.HTTPError as exc:
            print(f"\n请求失败：{exc}")
            continue
        print()
        history.extend([user, {"role": "assistant", "content": "".join(parts)}])


if __name__ == "__main__":
    main()
