"""上下文窗口裁剪示例。

模拟一个很小的上下文窗口。聊天应用常见策略：
1. system 指令必须保留
2. 当前用户问题必须保留
3. 历史消息按完整问答轮从新到旧尽量保留
4. 超预算的旧历史被裁掉
"""

from __future__ import annotations

import re


TOKEN_BUDGET = 120
RESERVED_FOR_ANSWER = 30

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]|[^\s]", re.VERBOSE)


def count_tokens(text: str) -> int:
    return len(TOKEN_PATTERN.findall(text))


def message_tokens(message: dict[str, str]) -> int:
    # role 也会进入请求结构，这里给它也计一点成本。
    return count_tokens(message["role"]) + count_tokens(message["content"])


def history_turns(history: list[dict[str, str]]) -> list[list[dict[str, str]]]:
    """把历史切成 user 开头的问答轮，避免保留孤立的 assistant 回复。"""
    turns: list[list[dict[str, str]]] = []
    current: list[dict[str, str]] = []

    for message in history:
        if message["role"] == "user":
            if current:
                turns.append(current)
            current = [message]
        else:
            current.append(message)

    if current:
        turns.append(current)
    return turns


def trim_messages(messages: list[dict[str, str]], input_budget: int) -> list[dict[str, str]]:
    system_messages = [m for m in messages if m["role"] == "system"]
    non_system = [m for m in messages if m["role"] != "system"]
    latest_user = non_system[-1]
    history = non_system[:-1]

    used = sum(message_tokens(m) for m in system_messages) + message_tokens(latest_user)
    selected_turns_reversed: list[list[dict[str, str]]] = []

    for turn in reversed(history_turns(history)):
        cost = sum(message_tokens(message) for message in turn)
        if used + cost > input_budget:
            continue
        selected_turns_reversed.append(turn)
        used += cost

    selected_history = [
        message
        for turn in reversed(selected_turns_reversed)
        for message in turn
    ]
    return system_messages + selected_history + [latest_user]


def print_messages(title: str, messages: list[dict[str, str]]) -> None:
    print(f"\n--- {title} ---")
    total = 0
    for index, message in enumerate(messages, start=1):
        cost = message_tokens(message)
        total += cost
        preview = message["content"].replace("\n", " ")[:46]
        print(f"{index:02d}. {message['role']:<9} {cost:>3} tokens  {preview}")
    print(f"合计：{total} tokens")


def main() -> None:
    messages = [
        {"role": "system", "content": "你是一个简洁、准确的 AI 工程学习助手。"},
        {"role": "user", "content": "我更喜欢你用前端类比解释后端概念。"},
        {"role": "assistant", "content": "好的，我会优先用 React、fetch、组件状态等类比来解释。"},
        {"role": "user", "content": "请记住，我现在正在学习阶段 1。"},
        {"role": "assistant", "content": "记住了，你正在学习阶段 1：LLM 认知与提示工程。"},
        {"role": "user", "content": "刚才我们还完成了 0.4 的前后端流式聊天。"},
        {"role": "assistant", "content": "很好，这是阶段 0 的收官项目：终端版和网页版最小聊天 demo。"},
        {"role": "user", "content": "现在请解释 token 和上下文窗口，并告诉我为什么长对话要裁剪历史。"},
    ]

    input_budget = TOKEN_BUDGET - RESERVED_FOR_ANSWER
    kept = trim_messages(messages, input_budget)

    print(f"总窗口：{TOKEN_BUDGET} tokens")
    print(f"预留输出：{RESERVED_FOR_ANSWER} tokens")
    print(f"输入预算：{input_budget} tokens")
    print_messages("原始 messages", messages)
    print_messages("裁剪后 messages", kept)

    dropped = len(messages) - len(kept)
    print(f"\n被裁掉的历史条数：{dropped}")
    print("观察：如果旧偏好被裁掉，模型后续就可能不再记得它。")


if __name__ == "__main__":
    main()
