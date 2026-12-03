"""1.1 编程练习：token 预算与历史裁剪。

运行：
  python lessons/1.1-LLM工作原理-直觉层/answers/token_budget.py

任务：
1. 完成 rough_tokens / count_tokens。
2. 打印每条消息的 token 数和总数。
3. 在预算内保留 system、当前问题和最近历史。

固定样例预留 30 token 时，窗口 80、120 只保留第 1、8 条消息；
窗口 200 还保留第 4 至 7 条。先裁掉的是最早的完整对话轮。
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
    return re.findall(r"[A-Za-z0-9_]+|[^\s]", text)


def count_tokens(text: str) -> int:
    return len(rough_tokens(text))


def message_tokens(message: dict[str, str]) -> int:
    # role 字段也算一点成本，因为真实请求里 role 也会进入 messages。
    return count_tokens(message["role"]) + count_tokens(message["content"])


def total_tokens(messages: list[dict[str, str]]) -> int:
    return sum(map(message_tokens, messages))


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
    last_user = next(i for i in reversed(range(len(messages))) if messages[i]["role"] == "user")
    selected = [i for i, m in enumerate(messages) if m["role"] == "system" or i == last_user]
    remaining = input_budget - total_tokens([messages[i] for i in selected])
    if remaining < 0:
        raise ValueError("输入预算不足以保留系统消息与当前问题")
    history = [i for i in range(last_user) if messages[i]["role"] != "system"]
    while len(history) >= 2:
        user, assistant = history[-2:]
        if (messages[user]["role"], messages[assistant]["role"]) != ("user", "assistant"):
            break
        cost = message_tokens(messages[user]) + message_tokens(messages[assistant])
        if cost > remaining:
            break
        remaining -= cost
        selected.extend((user, assistant))
        del history[-2:]
    return [messages[i].copy() for i in sorted(selected)]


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
