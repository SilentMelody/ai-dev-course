"""非流式对话：httpx 直连 DeepSeek API（OpenAI 兼容协议）。

要点：
- 供应商地址、模型名、密钥全部从环境变量读，代码里不留配置。
- 保留证书校验（不要写 verify=False，那等于关掉 TLS 校验）。
"""

import os

import httpx
from dotenv import load_dotenv

load_dotenv()  # 从项目根目录的 .env 读取密钥


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。")

    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你是一个简洁的助手，回答不超过 3 句话。"},
            {"role": "user", "content": "用一句话解释什么是 AI Agent。"},
        ],
        "temperature": 0.7,
        "max_tokens": 200,
    }

    response = httpx.post(
        f"{base_url}/chat/completions",
        json=body,
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=60,
    )
    response.raise_for_status()  # 非 2xx 抛异常，避免硬解析错误页
    data = response.json()

    answer = data["choices"][0]["message"]["content"]
    usage = data["usage"]
    print(f"回答：{answer}")
    print(f"token 用量：输入 {usage['prompt_tokens']}，输出 {usage['completion_tokens']}，合计 {usage['total_tokens']}")


if __name__ == "__main__":
    main()
