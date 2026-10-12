"""非流式对话：httpx 直连 DeepSeek API（OpenAI 兼容协议）。"""

import os

import httpx
from dotenv import load_dotenv

load_dotenv()  # 从项目根目录的 .env 读取密钥

API_KEY = os.environ["DEEPSEEK_API_KEY"]
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"

body = {
    "model": MODEL,
    "messages": [
        {"role": "system", "content": "你是一个简洁的助手，回答不超过 3 句话。"},
        {"role": "user", "content": "用一句话解释什么是 AI Agent。"},
    ],
    "temperature": 0.7,
    "max_tokens": 200,
}

response = httpx.post(
    f"{BASE_URL}/chat/completions",
    json=body,
    headers={"Authorization": f"Bearer {API_KEY}"},
    timeout=60,
    verify=False,
)
response.raise_for_status()  # 非 2xx 抛异常，避免硬解析错误页
data = response.json()

answer = data["choices"][0]["message"]["content"]
usage = data["usage"]
print(f"回答：{answer}")
print(f"token 用量：输入 {usage['prompt_tokens']}，输出 {usage['completion_tokens']}，合计 {usage['total_tokens']}")

