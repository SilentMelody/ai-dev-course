"""用 httpx 异步消费 SSE 流（async 版）。"""

import asyncio
import json

import httpx


async def main() -> None:
    url = "http://127.0.0.1:8000/v1/chat/completions"
    body = {"model": "mock-1", "messages": [{"role": "user", "content": "你好"}], "stream": True}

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
                print(delta, end="", flush=True)


if __name__ == "__main__":
    asyncio.run(main())

