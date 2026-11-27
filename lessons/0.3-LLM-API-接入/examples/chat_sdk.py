"""流式对话：openai SDK + DeepSeek（改 base_url 即切换供应商）。

要点：
- SDK 的价值是帮你处理鉴权、重试、错误类型和流式解析，不改变协议本身。
- 不要为了"先跑通"写 verify=False：那会关掉 TLS 证书校验，把密钥暴露在中间人攻击下。
"""

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。")

    client = OpenAI(
        api_key=api_key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )

    stream = client.chat.completions.create(
        model=os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
        messages=[{"role": "user", "content": "用一句话介绍什么是工作流编排。"}],
        stream=True,
        max_tokens=200,
    )

    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            print(delta, end="", flush=True)
    print("\n[流结束]")


if __name__ == "__main__":
    main()
