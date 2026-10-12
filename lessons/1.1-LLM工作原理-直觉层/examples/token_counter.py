"""近似 token 计数示例。

真实模型会使用自己的 tokenizer。本例只用于建立直觉：
- 连续英文/数字算 1 个 token
- 每个中文字符算 1 个 token
- 标点和符号各算 1 个 token
- 空白只做分隔
"""

from __future__ import annotations

import re


TOKEN_PATTERN = re.compile(
    r"""
    [A-Za-z0-9_]+        # 英文、数字、下划线组成的连续片段
    |[\u4e00-\u9fff]    # 单个中文字符
    |[^\s]              # 其他非空白字符：标点、括号、符号等
    """,
    re.VERBOSE,
)


def rough_tokens(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text)


def show(label: str, text: str) -> None:
    tokens = rough_tokens(text)
    print(f"\n--- {label} ---")
    print(text)
    print(f"近似 token 数：{len(tokens)}")
    print("tokens:", tokens)


def main() -> None:
    samples = [
        ("中文", "请用一句话解释什么是上下文窗口。"),
        ("英文", "Explain context window in one sentence."),
        ("中英混合", "React 前端如何消费 SSE stream？"),
        (
            "JSON",
            '{"role":"user","content":"请输出严格 JSON，不要 Markdown。"}',
        ),
        (
            "代码",
            "async function send() { const res = await fetch('/v1/chat') }",
        ),
    ]

    for label, text in samples:
        show(label, text)

    print("\n提示：这不是精确账单，只是帮你感受不同文本的 token 密度。")


if __name__ == "__main__":
    main()

