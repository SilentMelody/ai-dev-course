"""1.1 编程练习：token 预算与历史裁剪。

运行：
  python lessons/1.1-LLM工作原理-直觉层/exercise/token_budget.py

任务：
1. 完成 rough_tokens / count_tokens。
2. 打印每条消息的 token 数和总数。
3. 完成 trim_messages，在预算内保留 system、当前问题和最近历史。
"""

from __future__ import annotations

import re


TOKEN_BUDGET = 120
RESERVED_FOR_ANSWER = 30

MESSAGES = [
    {"role": "system", "content": "你是一个简洁、准确的 AI 工程学习助手。"},
    {"role": "user", "content": "我更喜欢你用前端类比解释后端概念。"},
    {"role": "assistant", "content": "好的，我会优先用 React、fetch、组件状态等类比来解释。"},
    {"role": "user", "content": "请记住，我现在正在学习阶段 1。"},
    {"role": "assistant", "content": "记住了，你正在学习阶段 1：LLM 认知与提示工程。"},
    {"role": "user", "content": "刚才我们还完成了 0.4 的前后端流式聊天。"},
    {"role": "assistant", "content": "很好，这是阶段 0 的收官项目：终端版和网页版最小聊天 demo。"},
    {"role": "user", "content": "现在请解释 token 和上下文窗口，并告诉我为什么长对话要裁剪历史。"},
]


def rough_tokens(text: str) -> list[str]:
    """返回近似 token 列表。

    规则：
    - 连续英文/数字/下划线算一个 token
    - 每个中文字符算一个 token
    - 其他非空白字符各算一个 token
    """
    # TODO 题 1：用 re.findall 实现。
    # 提示 pattern: r"[A-Za-z0-9_]+|[\u4e00-\u9fff]|[^\s]"
    return re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]|[^\s]", text)


def count_tokens(text: str) -> int:
    # TODO 题 1：返回 rough_tokens(text) 的长度。
    return len(rough_tokens(text))


def message_tokens(message: dict[str, str]) -> int:
    # role 字段也算一点成本，因为真实请求里 role 也会进入 messages。
    return count_tokens(message["role"]) + count_tokens(message["content"])


def total_tokens(messages: list[dict[str, str]]) -> int:
    # TODO 题 1：累加所有 message_tokens。
    return sum(message_tokens(message) for message in messages)


def trim_messages(
    messages: list[dict[str, str]],
    input_budget: int,
) -> list[dict[str, str]]:
    """在 input_budget 内裁剪历史。

    要求：
    - system 消息必须保留
    - 最后一条 user 消息必须保留
    - 历史消息按最近的完整问答轮尽量保留
    - 返回顺序仍然是原始对话顺序
    """
    # TODO 题 2：实现裁剪逻辑。
    last_user_message = [message for message in messages if message["role"] == "user"][-1]
    new_messages = []
    current_tokens = message_tokens(last_user_message) + message_tokens(messages[0])
    history = messages[1:-1]
    turns = []
    for i in range(0, len(history), 2):
        turns.append(history[i:i+2])
    for turn in reversed(turns):
        if current_tokens + message_tokens(turn[0]) + message_tokens(turn[1]) > input_budget:
            continue
        else:
            new_messages.insert(0, turn[1])
            new_messages.insert(0, turn[0])
            current_tokens += message_tokens(turn[0]) + message_tokens(turn[1])
    new_messages.insert(0, messages[0])
    new_messages.append(last_user_message)
    return new_messages


def print_report(title: str, messages: list[dict[str, str]]) -> None:
    print(f"\n--- {title} ---")
    for index, message in enumerate(messages, start=1):
        cost = message_tokens(message)
        preview = message["content"].replace("\n", " ")[:46]
        print(f"{index:02d}. {message['role']:<9} {cost:>3} tokens  {preview}")
    print(f"合计：{total_tokens(messages)} tokens")


def main() -> None:
    input_budget = TOKEN_BUDGET - RESERVED_FOR_ANSWER
    kept = trim_messages(MESSAGES, input_budget)

    print(f"总窗口：{TOKEN_BUDGET} tokens")
    print(f"预留输出：{RESERVED_FOR_ANSWER} tokens")
    print(f"输入预算：{input_budget} tokens")
    print_report("原始 messages", MESSAGES)
    print_report("裁剪后 messages", kept)


if __name__ == "__main__":
    main()
