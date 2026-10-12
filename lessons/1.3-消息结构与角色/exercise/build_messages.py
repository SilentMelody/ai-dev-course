"""1.3 编程练习：构造并校验聊天消息。

运行：
  python3 lessons/1.3-消息结构与角色/exercise/build_messages.py

这个练习不调用真实模型，只练习 messages 的结构。
"""

from __future__ import annotations


Message = dict[str, str]
ALLOWED_ROLES = {"system", "user", "assistant"}


def validate_messages(messages: list[Message]) -> None:
    """TODO 题 1：校验一份聊天消息。

    不合法时抛出 ValueError。需要满足：
    - 列表不能为空，第一条必须是 system。
    - role 只能是 system / user / assistant。
    - 每条 content 必须是非空字符串。
    - system 只能出现一次，且只能在第一条。
    - system 之后必须以 user 开始，并按 user / assistant 交替。
    """

    # raise NotImplementedError("请完成 validate_messages")
    if len(messages) == 0:
        raise ValueError("列表不能为空")
        
    for index, message in enumerate(messages):
        role = message.get("role")
        content = message.get("content")

        if role not in ALLOWED_ROLES:
            raise ValueError(f"第 {index + 1} 条 role 不合法")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"第 {index + 1} 条 content 必须是非空字符串")

        expected_role = "system" if index == 0 else (
            "user" if index % 2 == 1 else "assistant"
        )
        if role != expected_role:
            raise ValueError(f"第 {index + 1} 条必须是 {expected_role}")


def build_messages(
    system_prompt: str,
    history: list[Message],
    user_input: str,
) -> list[Message]:
    """TODO 题 2：构造下一次发送给模型的 messages。

    要求：
    - system_prompt 和 user_input 必须是非空字符串，否则抛 ValueError。
    - history 是已有的 user / assistant 消息，不应包含 system。
    - 返回新的列表：[system, *history, 当前 user]。
    - 不能修改传入的 history，也不能复用其中的字典对象。
    - 调用 validate_messages 检查最终结果后再返回。
    """

    # raise NotImplementedError("请完成 build_messages")
    if system_prompt == "":
        raise ValueError("system_prompt 不能为空")
    if user_input == "":
        raise ValueError("user_input 不能为空")
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(message.copy() for message in history)
    messages.append({"role": "user", "content": user_input})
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
