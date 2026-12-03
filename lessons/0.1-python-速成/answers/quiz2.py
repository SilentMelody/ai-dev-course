"""统计 0.1 示例消息中出现最多的 3 个单词。"""

import json
import re
from collections import Counter
from pathlib import Path

MESSAGES_FILE = Path(__file__).resolve().parents[1] / "examples" / "messages.json"


def count_words(text: str) -> dict[str, int]:
    return dict(Counter(re.findall(r"[^\W_]+", text.casefold())))


def main() -> None:
    messages = json.loads(MESSAGES_FILE.read_text(encoding="utf-8"))
    counts: Counter[str] = Counter()
    for message in messages:
        counts.update(count_words(message.get("content") or ""))
    for word, count in counts.most_common(3):
        print(f"{word}: {count}")


if __name__ == "__main__":
    main()
