"""编程题 1 参考答案：拼接完整回复并统计 chunk 数量。"""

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
    chunk_count = 0  # 用计数器，而不是 len(delta)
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
        chunk_count += 1
        print(delta, end="", flush=True)
    print(f"\n完整回复：{complete_content}（共 {chunk_count} 个 chunk）")

