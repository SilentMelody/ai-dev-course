"""编程题 1 参考答案：把 JS 的 filter + map 改写为列表推导。"""

messages = [
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好，有什么可以帮你？"},
    {"role": "user", "content": "帮我总结这段文字"},
]

# 等价 JS: messages.filter(m => (m.content || "").length > 5).map(m => m.role)
long_messages = [m for m in messages if len(m.get("content", "")) > 5]
print(", ".join(m.get("role", "") for m in long_messages))

