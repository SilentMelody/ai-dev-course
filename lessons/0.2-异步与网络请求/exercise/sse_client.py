"""用 httpx 消费本地 mock 的 SSE 流（同步版）。"""

import json

import httpx

url = "http://127.0.0.1:8000/v1/chat/completions"
body = {
    "model": "mock-1",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": True,
}

with httpx.stream("POST", url, json=body, timeout=30) as response:
    print(f"HTTP {response.status_code}")
    complete_content = ""
    for line in response.iter_lines():
        if not line.startswith("data: "):
            continue
        data = line[len("data: "):]
        if data == "[DONE]":
            print("\n[流结束]")
            break
        chunk = json.loads(data)
        delta = chunk["choices"][0]["delta"].get("content", "")
        complete_content += delta
        print(delta, end="", flush=True)
    print(f"\n完整回复：{complete_content}（共 {len(delta)} 个 chunk）")

