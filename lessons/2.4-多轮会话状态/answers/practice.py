"""第 2.4 课练习：会话窗口的三个操作。

多轮对话最常见的线上问题不是"模型不聪明"，而是：
  1. 历史越滚越长，最后超上下文被截断（而且截在工具调用中间）
  2. 系统提示被历史里的同名消息顶掉
  3. 估算 token 拍脑袋，预算永远不准

完成三个 任务 后运行：
  python3 lessons/2.4-多轮会话状态/answers/practice.py
"""

from __future__ import annotations

import copy
import math
import re


# ------------------------------------------------------------------ 任务 1
def estimate_tokens(text: str) -> int:
    """粗略估算 token 数（用于预算，不用于计费）。

    规则（固定公式，便于测试）：
    - 截止符：CJK 等非 ASCII 字符每个算 1 token；
    - ASCII 字母数字串按每 4 个字符 1 token 向上取整；
    - 结果至少为 1（空字符串也算 1，避免 0 预算死循环）。
    - text 不是字符串 → ValueError。
    """
    if not isinstance(text, str):
        raise ValueError("text 必须是字符串")
    ascii_tokens = sum(math.ceil(len(word) / 4) for word in re.findall(r"[a-zA-Z0-9]+", text))
    return max(1, ascii_tokens + sum(not char.isascii() for char in text))


# ------------------------------------------------------------------ 任务 2
def trim_turns(turns: list[dict], budget: int) -> list[dict]:
    """按预算保留**最新的连续若干轮**，返回深拷贝。

    约定：
    - 每轮形如 {"tokens": int > 0, "messages": list}，messages 非空。
    - budget 必须是非负整数。
    - 从最新一轮往前累加，放不下就**立即停止**（不允许跳过中间某轮再取更早的）。
    - 单轮 tokens 超过 budget → 返回 []（调用方应改用摘要）。
    - 不修改 turns。
    """
    if type(budget) is not int or budget < 0 or not isinstance(turns, list):
        raise ValueError("轮次或预算无效")
    for turn in turns:
        if (not isinstance(turn, dict) or type(turn.get("tokens")) is not int or turn["tokens"] <= 0
            or not isinstance(turn.get("messages"), list) or not turn["messages"]):
            raise ValueError("轮次必须包含正 token 数和消息")
    start = len(turns)
    for turn in reversed(turns):
        if turn["tokens"] > budget:
            break
        budget -= turn["tokens"]
        start -= 1
    return copy.deepcopy(turns[start:])


# ------------------------------------------------------------------ 任务 3
def merge_system(messages: list[dict], system: str) -> list[dict]:
    """保证历史里恰好有一条 system 消息，且在最前面。

    要求：
    - messages 是由字典组成的列表；每项必须有非空字符串 role，
      content 允许为 None 或字符串。
    - system 必须是非空字符串。
    - 去掉 messages 中所有 role == "system" 的项，把新的 system 放在最前。
    - 其余消息保持原顺序，深拷贝。
    - 不修改 messages。
    """
    if not isinstance(system, str) or not system.strip() or not isinstance(messages, list):
        raise ValueError("系统提示或消息列表无效")
    kept = [{"role": "system", "content": system}]
    for message in messages:
        role = message.get("role") if isinstance(message, dict) else None
        if not isinstance(role, str) or not role.strip() or not isinstance(message.get("content"), (str, type(None))):
            raise ValueError("消息格式无效")
        if role != "system":
            kept.append(copy.deepcopy(message))
    return kept


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- estimate_tokens
    assert estimate_tokens("你好") == 2
    assert estimate_tokens("hello") == 2
    assert estimate_tokens("你好hello") == 4
    assert estimate_tokens("") == 1
    assert estimate_tokens("a" * 9) == 3
    try:
        estimate_tokens(123)  # type: ignore[arg-type]
    except ValueError:
        pass
    else:
        raise AssertionError("非字符串应拒绝")

    # ---------- trim_turns
    turns = [{"tokens": n, "messages": [str(n)]} for n in (3, 7, 4)]
    assert trim_turns(turns, 3) == []
    assert [turn["tokens"] for turn in trim_turns(turns, 8)] == [4]
    assert [turn["tokens"] for turn in trim_turns(turns, 11)] == [7, 4]
    assert [turn["tokens"] for turn in trim_turns(turns, 14)] == [3, 7, 4]
    assert trim_turns(turns, 0) == []
    copied = trim_turns(turns, 14)
    copied[0]["messages"].append("new")
    assert turns[0]["messages"] == ["3"], "必须深拷贝"

    for bad_budget in (-1, 1.5, True):
        try:
            trim_turns(turns, bad_budget)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 budget：{bad_budget!r}")
    for bad_turns in ([{"tokens": 0, "messages": ["x"]}],
                      [{"tokens": 1, "messages": []}],
                      [{"tokens": 2}]):
        try:
            trim_turns(bad_turns, 10)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_turns}")

    # ---------- merge_system
    history = [
        {"role": "system", "content": "旧系统提示"},
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "你好，有什么可以帮你？"},
        {"role": "system", "content": "另一个系统提示"},
    ]
    merged = merge_system(history, "你是客服助手")
    assert [row["role"] for row in merged] == ["system", "user", "assistant"]
    assert merged[0]["content"] == "你是客服助手"
    assert len(history) == 4, "不得修改输入"

    assert merge_system([], "s") == [{"role": "system", "content": "s"}]
    assert len(merge_system([{"role": "system", "content": "x"}], "y")) == 1

    for bad_system in ("", "   "):
        try:
            merge_system(history, bad_system)
        except ValueError:
            pass
        else:
            raise AssertionError("空 system 应拒绝")
    for bad_messages in ([{"role": ""}], [{"content": "x"}], ["not a dict"]):
        try:
            merge_system(bad_messages, "s")
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_messages}")

    print("验收通过 ✅")
