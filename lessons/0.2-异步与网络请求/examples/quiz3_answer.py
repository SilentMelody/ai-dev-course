"""题 3 参考答案：用 asyncio.gather 并发请求两个问题。"""

import asyncio
import json

import httpx

url = "http://127.0.0.1:8000/v1/chat/completions"


async def fetch(content: str) -> None:
    body = {"model": "mock-1", "messages": [{"role": "user", "content": content}], "stream": True}
    async with httpx.AsyncClient() as client:
        async with client.stream("POST", url, json=body, timeout=30) as response:
            print(f"[{content}] HTTP {response.status_code}")
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[len("data: "):]
                if data == "[DONE]":
                    print(f"[{content}] 流结束")
                    break
                chunk = json.loads(data)
                delta = chunk["choices"][0]["delta"].get("content", "")
                print(f"[{content}] {delta}")  # 每个 chunk 一行，交错一目了然


async def main() -> None:
    await asyncio.gather(fetch("你好"), fetch("你是谁"))


if __name__ == "__main__":
    asyncio.run(main())

