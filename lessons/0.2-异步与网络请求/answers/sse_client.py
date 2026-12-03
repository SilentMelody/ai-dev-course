"""0.2 题 1：拼接 SSE 回复并统计正文块。"""

import json
from collections.abc import Iterable, Iterator

import httpx

URL = "http://127.0.0.1:8000/v1/chat/completions"
BODY = {
    "model": "mock-1",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": True,
}


def iter_deltas(lines: Iterable[str]) -> Iterator[str]:
    """提供读取 data 行的基础代码。"""
    for line in lines:
        if not line.startswith("data: "):
            continue
        data = line[len("data: "):]
        if data == "[DONE]":
            return
        chunk = json.loads(data)
        yield chunk["choices"][0]["delta"].get("content", "")


def collect_reply(deltas: Iterable[str]) -> tuple[str, int]:
    chunks = []
    for delta in deltas:
        if delta:
            chunks.append(delta)
            print(delta, end="", flush=True)
    return "".join(chunks), len(chunks)


def main() -> None:
    with httpx.stream("POST", URL, json=BODY, timeout=30) as response:
        response.raise_for_status()
        reply, count = collect_reply(iter_deltas(response.iter_lines()))
    print(f"\n完整回复：{reply}（共 {count} 个 chunk）")


if __name__ == "__main__":
    main()
