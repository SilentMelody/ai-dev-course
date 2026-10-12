messages = [
  { "role": "user", "content": "你好" },
  { "role": "assistant", "content": "你好，有什么可以帮你？" },
  { "role": "user", "content": "帮我总结这段文字" },
]
longMessages = [m for m in messages if len(m.get("content", "")) > 5]
print(", ".join(m.get("role", "") for m in longMessages))

