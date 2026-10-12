import json
import sys
from pathlib import Path

def load_messages(path: str) -> list[dict]:
    """读取 JSON 文件，返回消息列表。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("JSON 顶层必须是数组")
    return data

def count_words(text: str) -> dict:
    words = text.findall(r"\w+", text.lower())
    count_word = {}
    for word in words:
        count_word[word] = count_word.get(word, 0) + 1
    return count_word

def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "messages.json"
    messages = load_messages(path)

    count_word_all = {}
    for message in messages:
        count_word = count_words(message.get("content", ""))
        for word in count_word:
            count_word_all[word] = count_word_all.get(word, 0) + count_word[word]
    top3 = sorted(count_word_all.items(), key=lambda x: x[1], reverse=True)[:3]
    for word, count in top3:
        print(f"{word}: {count}")

if __name__ == "__main__":
    main()