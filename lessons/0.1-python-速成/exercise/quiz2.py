"""统计 0.1 示例消息中出现最多的 3 个单词。"""

from pathlib import Path

MESSAGES_FILE = Path(__file__).resolve().parents[1] / "examples" / "messages.json"


def count_words(text: str) -> dict[str, int]:
    # TODO 统计词频，忽略大小写和标点。
    raise NotImplementedError("请完成 count_words")


def main() -> None:
    # TODO 读取 MESSAGES_FILE，汇总所有 content 的词频并打印前三名。
    raise NotImplementedError("请完成题 2")


if __name__ == "__main__":
    main()
