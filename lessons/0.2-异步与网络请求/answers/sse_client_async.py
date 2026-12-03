"""用 httpx 异步消费 SSE 流（async 版）。"""

import asyncio
import json

import httpx


async def stream_once(content: str) -> None:
    url = "http://127.0.0.1:8000/v1/chat/completions"
    body = {"model": "mock-1", "messages": [{"role": "user", "content": content}], "stream": True}

    async with httpx.AsyncClient() as client:
        async with client.stream("POST", url, json=body, timeout=30) as response:
            response.raise_for_status()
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


async def main() -> None:
    await asyncio.gather(stream_once("你好"), stream_once("请解释 SSE"))


if __name__ == "__main__":
    asyncio.run(main())

