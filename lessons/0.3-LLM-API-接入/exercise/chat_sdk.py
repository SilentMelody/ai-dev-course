"""流式对话：openai SDK + DeepSeek（改 base_url 即切换供应商）。"""

import os
import httpx

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
    http_client=httpx.Client(verify=False),  # SSL 校验在这里关
)

stream = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "请计算：17 × 23 等于多少？"}],
    stream=True,
)

print("[deepseek-chat]")
for chunk in stream:
    delta = chunk.choices[0].delta.content
    if delta:
        print(delta, end="", flush=True)
print("\n[流结束]\n")

stream = client.chat.completions.create(
    model="deepseek-reasoner",
    messages=[{"role": "user", "content": "请计算：17 × 23 等于多少？"}],
    stream=True,
)

print("[deepseek-reasoner]")
seen_answer = False
for chunk in stream:
    reasoning = chunk.choices[0].delta.reasoning_content
    if reasoning:
        print(reasoning, end="", flush=True)
    delta = chunk.choices[0].delta.content
    if delta and not seen_answer:
        print("\n\n[回答] ", end="")
        seen_answer = True
    if delta:
        print(delta, end="", flush=True)
print("\n[流结束]")
