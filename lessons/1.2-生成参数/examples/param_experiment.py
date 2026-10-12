"""真实 API 参数实验（可选）。

运行会产生少量 API 消耗：
  source .venv/bin/activate
  python lessons/1.2-生成参数/examples/param_experiment.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.environ["DEEPSEEK_API_KEY"]
BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

PROMPT = "请给一个 AI 学习笔记应用起 5 个名字，每个名字后用一句话解释。"


def call_model(**params) -> dict:
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "你是一个简洁的产品命名顾问。"},
            {"role": "user", "content": PROMPT},
        ],
        "stream": False,
        **params,
    }

    with httpx.Client(timeout=60, verify=False) as client:
        response = client.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}"},
            json=body,
        )
        response.raise_for_status()
        return response.json()


def print_result(title: str, params: dict) -> None:
    print(f"\n=== {title} ===")
    print("params:", json.dumps(params, ensure_ascii=False))
    data = call_model(**params)
    content = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    print(content)
    if usage:
        print("\nusage:", usage)


def main() -> None:
    cases = [
        ("低温：更稳定", {"temperature": 0.1, "max_tokens": 220}),
        ("中温：自然变化", {"temperature": 0.8, "max_tokens": 220}),
        ("高温：更发散", {"temperature": 1.2, "max_tokens": 220}),
        ("短输出：max_tokens=40", {"temperature": 0.8, "max_tokens": 40}),
        ("stop 过早截断示例", {"temperature": 0.8, "max_tokens": 220, "stop": ["。"]}),
    ]

    for title, params in cases:
        print_result(title, params)


if __name__ == "__main__":
    main()

