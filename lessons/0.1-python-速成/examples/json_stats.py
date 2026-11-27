"""读取一个 JSON 文件并统计消息，演示 Python 常用语法（JS 开发者视角）。"""

import json
import sys
from pathlib import Path


def load_messages(path: str) -> list[dict]:
    """读取 JSON 文件，返回消息列表。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("JSON 顶层必须是数组")
    return data


def main() -> None:
    # 默认读同目录的 messages.json：不依赖当前工作目录
    path = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).with_name("messages.json"))
    messages = load_messages(path)

    # 列表推导：等价 JS 的 .map()
    roles = [m.get("role", "unknown") for m in messages]

    # 分组统计：等价 JS 里 reduce 到对象
    role_count: dict[str, int] = {}
    for role in roles:
        role_count[role] = role_count.get(role, 0) + 1

    # f-string + 三元表达式
    has_tool_calls = any("tool_calls" in m for m in messages)
    print(f"消息总数: {len(messages)}")
    print(f"角色分布: {role_count}")
    print(f"包含工具调用: {'是' if has_tool_calls else '否'}")

    # 按内容长度取最长的一条：max(iterable, key=...)
    longest = max(messages, key=lambda m: len(m.get("content", "") or ""))
    content = longest.get("content", "") or ""
    print(f"最长消息({longest.get('role')}): {content[:50]}{'...' if len(content) > 50 else ''}")


if __name__ == "__main__":
    main()

