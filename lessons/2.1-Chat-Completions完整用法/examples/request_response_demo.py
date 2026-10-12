"""本地示例：查看 Chat Completions 请求体并解析非流式响应。"""

from __future__ import annotations

import json
from typing import Any


def build_body() -> dict[str, Any]:
    return {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "你是简洁的 AI 助手。"},
            {"role": "user", "content": "用一句话解释什么是 RAG。"},
        ],
        "temperature": 0.3,
        "max_tokens": 120,
        "stream": False,
    }


def print_response(data: dict[str, Any]) -> None:
    choice = data["choices"][0]
    content = choice["message"]["content"]
    finish_reason = choice.get("finish_reason")
    usage = data.get("usage", {})

    print("回答：", content)
    print("finish_reason：", finish_reason)
    print("usage：", usage)
    if finish_reason == "length":
        print("提示：输出可能被 max_tokens 截断，不能视为完整结果。")


def main() -> None:
    body = build_body()
    print("=== 请求体 ===")
    print(json.dumps(body, ensure_ascii=False, indent=2))

    responses = [
        (
            "自然结束",
            {
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "RAG 会检索相关资料，再基于资料生成回答。"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 24, "completion_tokens": 18, "total_tokens": 42},
            },
        ),
        (
            "被 token 预算截断",
            {
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "RAG 会先检索相关资料，然后"},
                        "finish_reason": "length",
                    }
                ],
                "usage": {"prompt_tokens": 24, "completion_tokens": 20, "total_tokens": 44},
            },
        ),
    ]

    for title, response in responses:
        print(f"\n=== {title} ===")
        print_response(response)


if __name__ == "__main__":
    main()
