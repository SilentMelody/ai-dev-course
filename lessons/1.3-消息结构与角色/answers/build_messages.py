"""1.3 编程练习：构造并校验聊天消息。

运行：
  python3 lessons/1.3-消息结构与角色/answers/build_messages.py

这个练习不调用真实模型，只练习 messages 的结构。
"""

from __future__ import annotations


Message = dict[str, str]
ALLOWED_ROLES = {"system", "user", "assistant"}


def validate_messages(messages: list[Message]) -> None:
    """任务 题 1：校验一份聊天消息。

    不合法时抛出 ValueError。需要满足：
    - 列表不能为空，第一条必须是 system。
    - role 只能是 system / user / assistant。
    - 每条 content 必须是非空字符串。
    - system 只能出现一次，且只能在第一条。
    - system 之后必须以 user 开始，并按 user / assistant 交替。
    """

    if not isinstance(messages, list) or not messages:
        raise ValueError("messages 必须是非空列表")
    for i, message in enumerate(messages):
        expected = "system" if i == 0 else "user" if i % 2 else "assistant"
        if not isinstance(message, dict) or message.get("role") != expected:
            raise ValueError(f"第 {i + 1} 条消息需要 role={expected}")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content 必须是非空字符串")


def build_messages(
    system_prompt: str,
    history: list[Message],
    user_input: str,
) -> list[Message]:
    """任务 题 2：构造下一次发送给模型的 messages。

    要求：
    - system_prompt 和 user_input 必须是非空字符串，否则抛 ValueError。
    - history 是已有的 user / assistant 消息，不应包含 system。
    - 返回新的列表：[system, *history, 当前 user]。
    - 不能修改传入的 history，也不能复用其中的字典对象。
    - 调用 validate_messages 检查最终结果后再返回。
    """

    if not isinstance(history, list) or any(not isinstance(message, dict) for message in history):
        raise ValueError("history 必须是字典列表")
    messages = [
        {"role": "system", "content": system_prompt},
        *(message.copy() for message in history),
        {"role": "user", "content": user_input},
    ]
    validate_messages(messages)
    return messages


def main() -> None:
    history = [
        {"role": "user", "content": "我周末想带孩子去上海玩。"},
        {"role": "assistant", "content": "可以安排科技馆和动物园，各用一天。"},
    ]

    messages = build_messages(
        "你是简洁的旅行助手，只给出可执行建议。",
        history,
        "如果周日下雨，第二天应该怎么调整？",
    )

    print("构造成功：")
    for message in messages:
        print(f"- {message['role']}: {message['content']}")

    assert history == [
        {"role": "user", "content": "我周末想带孩子去上海玩。"},
        {"role": "assistant", "content": "可以安排科技馆和动物园，各用一天。"},
    ]
    assert messages[0]["role"] == "system"
    assert messages[-1]["role"] == "user"
    print("\n验收通过：history 未被修改，消息顺序正确。")


if __name__ == "__main__":
    main()
