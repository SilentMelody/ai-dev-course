"""真实 API 示例：比较模糊提示词与明确提示词。

运行会产生少量 API 消耗：
  source .venv/bin/activate
  python3 lessons/1.4-提示工程基础/examples/deepseek_prompt_compare.py
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

SOURCE = "订单 A102 已退款 199 元，预计 3 个工作日到账。用户还询问发票重开流程。"

CASES = [
    ("模糊提示词", f"总结一下这段内容：{SOURCE}"),
    (
        "明确提示词",
        f"""任务：总结 <article> 与 </article> 中的售后记录。
约束：输出 2 条；保留明确出现的金额和时间；不要添加资料中没有的结论。
输出：每条以 \"- \" 开头，不要标题。

<article>
{SOURCE}
</article>""",
    ),
]


def call_model(prompt: str, api_key: str) -> str:
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "你是严谨的中文售后助手。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 180,
        "stream": False,
    }

    with httpx.Client(timeout=60) as client:
        response = client.post(
            f"{BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=body,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY；请在项目根目录 .env 中配置后重试。")

    for title, prompt in CASES:
        print(f"\n=== {title} ===")
        print(call_model(prompt, api_key))


if __name__ == "__main__":
    main()
