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
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model 必须是非空字符串")
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages 必须是非空列表")
    if not all(isinstance(message, dict) and set(message.keys()) == {"role", "content"} and isinstance(message["role"], str) and message["role"] in ALLOWED_ROLES and isinstance(message["content"], str) and message["content"].strip() for message in messages):
        raise ValueError("messages 中的每条消息必须仅含 role、content 两个字段，且 role 必须在 ALLOWED_ROLES 中，content 必须是非空字符串")
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not 0 <= temperature <= 2:
        raise ValueError("temperature 必须是 0 到 2 的数字")
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or not 1 <= max_tokens <= 4096:
        raise ValueError("max_tokens 必须是 1 到 4096 的整数")
    return {
        "model": model,
        "messages": [message.copy() for message in messages],
        "stream": False,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }


def extract_completion(data: Any) -> dict[str, Any]:
    """TODO 题 2：安全提取非流式响应的关键字段。

要求：
    - data 是字典，choices 是非空列表；第一项有 message 字典。
    - content 是非空字符串；finish_reason 是 None 或非空字符串。
    - usage 缺失时返回空字典；存在时必须为字典。
    - 返回 {"content": ..., "finish_reason": ..., "usage": ...}。
    - 所有不合法情况都抛 ValueError，而不是 KeyError / TypeError。
    """

    if not isinstance(data, dict):
        raise ValueError("data 必须是非空字典")
    if set(data) not in ({"choices"}, {"choices", "usage"}):
        raise ValueError("data 只能包含 choices 和可选 usage")
    if not isinstance(data["choices"], list) or not data["choices"]:
        raise ValueError("choices 必须是非空列表")
    if not isinstance(data["choices"][0], dict) or not set(data["choices"][0].keys()) == {"message", "finish_reason"}:
        raise ValueError("choices 中的每条消息必须仅含 message、finish_reason 两个字段")
    if not isinstance(data["choices"][0]["message"], dict) or not set(data["choices"][0]["message"].keys()) == {"role", "content"}:
        raise ValueError("choices 中的每条消息的 message 必须仅含 role、content 两个字段")
    if not isinstance(data["choices"][0]["message"]["content"], str) or not data["choices"][0]["message"]["content"].strip():
        raise ValueError("choices 中的每条消息的 message 的 content 必须是非空字符串")
    if not isinstance(data["choices"][0]["finish_reason"], (type(None), str)) or (data["choices"][0]["finish_reason"] is not None and not data["choices"][0]["finish_reason"].strip()):
        raise ValueError("choices 中的每条消息的 finish_reason 必须是非空字符串或 None")

    if "usage" not in data:
        usage = {}
    else:
        usage = data["usage"]
        if not isinstance(usage, dict):
            raise ValueError("usage 存在时必须是字典")

        for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
            if field in usage:
                value = usage[field]
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(f"usage.{field} 必须是非负整数")

    return {
        "content": data["choices"][0]["message"]["content"],
        "finish_reason": data["choices"][0]["finish_reason"],
        "usage": usage,
    }

def ensure_complete(completion: dict[str, Any]) -> None:
    """TODO 题 3：拒绝被 token 预算截断的结果。

要求：
    - completion 必须有非空字符串 content，以及 None 或非空字符串 finish_reason。
    - finish_reason 为 "length" 时抛 ValueError。
    - "stop" 和其他未知但非空的 finish_reason 可以通过。
    """
    if not isinstance(completion, dict) or not set(completion.keys()) == {"content", "finish_reason", "usage"}:
        raise ValueError("completion 必须是非空字典，且必须含 content、finish_reason 两个字段")
    if not isinstance(completion["content"], str) or not completion["content"].strip():
        raise ValueError("completion 的 content 必须是非空字符串")
    if not isinstance(completion["finish_reason"], (type(None), str)) or not (completion["finish_reason"] is None or completion["finish_reason"].strip()):
        raise ValueError("completion 的 finish_reason 必须是非空字符串或 None")
    if completion["finish_reason"] == "length":
        raise ValueError("completion 的 finish_reason 不能为 length")
    return completion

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
