"""用 httpx 异步消费 SSE 流（async 版）。"""

import asyncio
import json

import httpx


async def stream_once(content: str) -> None:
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
                print(delta, end="", flush=True)


async def main() -> None:
    # TODO 题 3。用 asyncio.gather 并发调用 stream_once，传入两个不同的问题。
    raise NotImplementedError("请完成题 3 的并发请求")


if __name__ == "__main__":
    asyncio.run(main())

