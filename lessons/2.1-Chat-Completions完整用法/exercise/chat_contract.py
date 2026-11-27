"""2.1 编程练习：构造请求体并安全解析 Chat Completions 响应。

运行：
  python3 lessons/2.1-Chat-Completions完整用法/exercise/chat_contract.py

本练习不调用真实 API，只处理模拟请求和响应。
"""

from __future__ import annotations

from typing import Any


ALLOWED_ROLES = {"system", "user", "assistant"}


def build_chat_body(
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
) -> dict[str, Any]:
    """TODO 题 1：构造并校验非流式 Chat Completions 请求体。

要求：
    - model 是非空字符串；messages 是非空列表；每条仅含 role、content 两个字段。
    - role 只能在 ALLOWED_ROLES；content 是非空字符串。
    - temperature 是 0 到 2 的数字，bool 不能当数字。
    - max_tokens 是 1 到 4096 的整数，bool 不能当整数。
    - 返回新对象：复制 messages 中每个字典；stream 必须为 False。
    """
    raise NotImplementedError("请完成 build_chat_body")


def extract_completion(data: Any) -> dict[str, Any]:
    """TODO 题 2：安全提取非流式响应的关键字段。

要求：
    - data 是字典，choices 是非空列表；第一项有 message 字典。
    - content 是非空字符串；finish_reason 是 None 或非空字符串。
    - usage 缺失时返回空字典；存在时必须为字典。
    - 返回 {"content": ..., "finish_reason": ..., "usage": ...}。
    - 所有不合法情况都抛 ValueError，而不是 KeyError / TypeError。
    """

    raise NotImplementedError("请完成 extract_completion")

def ensure_complete(completion: dict[str, Any]) -> None:
    """TODO 题 3：拒绝被 token 预算截断的结果。

要求：
    - completion 必须有非空字符串 content，以及 None 或非空字符串 finish_reason。
    - finish_reason 为 "length" 时抛 ValueError。
    - "stop" 和其他未知但非空的 finish_reason 可以通过。
    """
    raise NotImplementedError("请完成 ensure_complete")

def main() -> None:
    history = [
        {"role": "system", "content": "你是简洁的学习助手。"},
        {"role": "user", "content": "解释什么是 RAG。"},
    ]
    response = {
        "choices": [
            {
                "message": {"role": "assistant", "content": "RAG 会检索相关资料，再基于资料生成回答。"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 20, "completion_tokens": 18, "total_tokens": 38},
    }

    body = build_chat_body("deepseek-chat", history, temperature=0.3, max_tokens=120)
    completion = extract_completion(response)
    print(completion)
    ensure_complete(completion)

    print("请求 stream：", body["stream"])
    print("回答：", completion["content"])
    print("usage：", completion["usage"])
    assert body["messages"] is not history
    assert body["messages"][0] is not history[0]
    print("\n验收通过：请求和响应均符合应用契约。")


if __name__ == "__main__":
    main()
