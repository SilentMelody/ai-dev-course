"""用 httpx 异步消费 SSE 流（async 版）。用 asyncio.gather 同时请求两个不同问题的答案。"""

import asyncio
import json

import httpx


async def fetch(content: str) -> None:
    url = "http://127.0.0.1:8000/v1/chat/completions"
    body = {"model": "mock-1", "messages": [{"role": "user", "content": content}], "stream": True}

    async with httpx.AsyncClient() as client:
        async with client.stream("POST", url, json=body, timeout=30) as response:
            print(f"HTTP {response.status_code}")
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[len("data: "):]
                if data == "[DONE]":
                    print("\n[流结束]")
                    break
                chunk = json.loads(data)
                delta = chunk["choices"][0]["delta"].get("content", "")
                print(delta)

async def main() -> None:
    await asyncio.gather(fetch("你好"), fetch("你是谁"))

if __name__ == "__main__":
    asyncio.run(main())

