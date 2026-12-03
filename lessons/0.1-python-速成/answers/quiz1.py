"""用列表推导式重写 0.1 的 JS 练习。"""

MESSAGES = [
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好，有什么可以帮你？"},
    {"role": "user", "content": "帮我总结这段文字"},
]


def main() -> None:
    roles = [m["role"] for m in MESSAGES if len(m.get("content") or "") > 5]
    print(f"{', '.join(roles)}")


if __name__ == "__main__":
    main()
