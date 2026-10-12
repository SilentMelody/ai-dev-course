"""编程题 2 参考答案：统计消息内容中出现最多的 3 个词。"""

import json
import re
import sys
from pathlib import Path


def load_messages(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("JSON 顶层必须是数组")
    return data


def count_words(text: str) -> dict[str, int]:
    """按单词统计（忽略大小写与标点）。

    注意：Python 的 \\w 能匹配中文，JS 正则的 \\w 默认只匹配 ASCII。
    """
    words = re.findall(r"\w+", text.lower())
    counts: dict[str, int] = {}
    for word in words:
        counts[word] = counts.get(word, 0) + 1
    return counts


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "messages.json"
    messages = load_messages(path)

    total: dict[str, int] = {}
    for message in messages:
        for word, count in count_words(message.get("content", "")).items():
            total[word] = total.get(word, 0) + count

    top3 = sorted(total.items(), key=lambda item: item[1], reverse=True)[:3]
    for word, count in top3:
        print(f"{word}: {count}")


if __name__ == "__main__":
    main()

