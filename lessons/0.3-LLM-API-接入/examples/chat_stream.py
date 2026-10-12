"""流式对话：httpx + SSE 逐字输出（复用 0.2 课的解析技能）。"""

import json
import os

import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ["DEEPSEEK_API_KEY"]
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"

body = {
    "model": MODEL,
    "messages": [{"role": "user", "content": "用三句话介绍 LangChain。"}],
    "stream": True,
}

with httpx.stream(
    "POST",
    f"{BASE_URL}/chat/completions",
    json=body,
    headers={"Authorization": f"Bearer {API_KEY}"},
    timeout=60,
    verify=False,
) as response:
    response.raise_for_status()
    for line in response.iter_lines():
        if not line.startswith("data: "):
            continue
        data = line[len("data: "):]
        if data == "[DONE]":
            print("\n[流结束]")
            break
        chunk = json.loads(data)
        delta = chunk["choices"][0]["delta"].get("content", "")
        if delta:
            print(delta, end="", flush=True)

