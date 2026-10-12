"""本地示例：构造发送给聊天模型的多轮 messages。"""

from __future__ import annotations


def print_messages(messages: list[dict[str, str]]) -> None:
    for index, message in enumerate(messages, start=1):
        print(f"{index}. {message['role']}: {message['content']}")


def main() -> None:
    messages = [
        {
            "role": "system",
            "content": "你是简洁的旅行助手，只给出可执行建议。",
        },
        {
            "role": "user",
            "content": "帮我安排上海两日亲子游。",
        },
        {
            "role": "assistant",
            "content": "第一天去上海科技馆，第二天去上海动物园；每天安排一个主要景点。",
        },
        {
            "role": "user",
            "content": "第二天遇到下雨怎么办？",
        },
    ]

    print("第二轮请求发送给模型的 messages：\n")
    print_messages(messages)
    print("\n模型能从第 3 条 assistant 消息得知“第二天”原本安排的是上海动物园。")


if __name__ == "__main__":
    main()
