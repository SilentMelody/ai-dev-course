"""真实 API 示例：要求 DeepSeek 只根据给定资料回答，并校验引用。

运行会产生少量 API 消耗：
  source .venv/bin/activate
  python3 lessons/1.6-幻觉与限制/examples/deepseek_grounded_answer.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
SOURCES = {
    "policy-2026-01": "退款到账通常需要 3～5 个工作日。",
    "invoice-2026-02": "电子发票可在订单完成后 30 天内申请重开。",
}


def validate_response(data: Any) -> None:
    if not isinstance(data, dict) or set(data) != {"status", "answer", "citations"}:
        raise ValueError("回答字段不符合契约")
    if data["status"] not in {"answer", "insufficient_evidence"}:
        raise ValueError("status 不合法")
    if not isinstance(data["answer"], str) or not isinstance(data["citations"], list):
        raise ValueError("answer 或 citations 类型错误")
    if data["status"] == "answer" and not data["citations"]:
        raise ValueError("回答必须带引用")
    if data["status"] == "insufficient_evidence" and data["citations"]:
        raise ValueError("信息不足时不应带引用")

    for citation in data["citations"]:
        if not isinstance(citation, dict) or set(citation) != {"source_id", "quote"}:
            raise ValueError("引用字段不符合契约")
        source_id = citation["source_id"]
        quote = citation["quote"]
        if source_id not in SOURCES or not isinstance(quote, str) or quote not in SOURCES[source_id]:
            raise ValueError("引用无法在来源中验证")


def main() -> None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY；请在项目根目录 .env 中配置后重试。")

    source_text = "\n".join(f"[{source_id}] {text}" for source_id, text in SOURCES.items())
    prompt = f"""只依据 <sources> 中资料回答问题，不要使用外部知识补全。
资料不足时 status 设为 insufficient_evidence，answer 写“信息不足。”，citations 设为空数组。
能回答时 status 设为 answer，citations 至少有一项，quote 必须逐字来自对应来源。
只输出 JSON 对象，字段恰好为 status、answer、citations；每条 citation 恰好为 source_id、quote。

<sources>
{source_text}
</sources>

问题：退款是否免手续费？"""
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "你是严谨的客服知识库助手。"},
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "max_tokens": 260,
        "stream": False,
    }

    with httpx.Client(timeout=60) as client:
        response = client.post(
            f"{BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=body,
        )
        response.raise_for_status()

    content = response.json()["choices"][0]["message"]["content"]
    print("模型原始输出：", content)
    try:
        data = json.loads(content)
        validate_response(data)
    except (json.JSONDecodeError, ValueError) as error:
        raise SystemExit(f"回答未通过证据校验：{error}") from error
    print("\n引用校验通过：", data)


if __name__ == "__main__":
    main()
