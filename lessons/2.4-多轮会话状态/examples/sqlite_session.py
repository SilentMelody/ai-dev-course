"""在临时 SQLite 文件中演示会话隔离、持久化与版本冲突。"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from demo import recent_turns


class SessionConflict(Exception):
    """模型开始处理之后，本会话已经写入其他轮次。"""


def initialize(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS turns (
            owner TEXT NOT NULL,
            session TEXT NOT NULL,
            version INTEGER NOT NULL,
            tokens INTEGER NOT NULL,
            messages TEXT NOT NULL,
            PRIMARY KEY (owner, session, version)
        )
    """)


def load(db, owner, session):
    rows = db.execute("""
        SELECT tokens, messages FROM turns
        WHERE owner = ? AND session = ? ORDER BY version
    """, (owner, session))
    history = [{"tokens": tokens, "messages": json.loads(messages)} for tokens, messages in rows]
    return len(history), history


def append(db, owner, session, expected_version, turn):
    # 教学版用 INSERT ... SELECT 做原子的版本检查。已有轮次保留连续版本号。
    with db:
        inserted = db.execute("""
            INSERT INTO turns (owner, session, version, tokens, messages)
            SELECT ?, ?, ? + 1, ?, ?
            WHERE ? = COALESCE((SELECT MAX(version) FROM turns WHERE owner = ? AND session = ?), 0)
        """, (owner, session, expected_version, turn["tokens"],
              json.dumps(turn["messages"], ensure_ascii=False), expected_version, owner, session))
        if inserted.rowcount != 1:
            raise SessionConflict("会话版本已更新")


def turn(question, answer, tokens):
    return {"tokens": tokens, "messages": [
        {"role": "user", "content": question}, {"role": "assistant", "content": answer},
    ]}


def main():
    with TemporaryDirectory() as temp:
        path = Path(temp) / "sessions.sqlite"
        with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(path)) as other:
            initialize(db)
            append(db, "u1", "chat", 0, turn("我叫小林", "你好，小林。", 15))
            version, _ = load(other, "u1", "chat")
            append(db, "u1", "chat", version, turn("我叫什么？", "小林。", 9))
            try:
                append(other, "u1", "chat", version, turn("另一个问题", "另一条回答", 7))
            except SessionConflict:
                print("检测到旧版本提交")
            else:
                raise AssertionError("应检测到版本冲突")
        with closing(sqlite3.connect(path)) as db:
            version, history = load(db, "u1", "chat")
            assert version == 2 and load(db, "u2", "chat") == (0, [])
            assert recent_turns(history, 9) == history[-1:]
            print("完整轮数", len(history), "窗口轮数", len(recent_turns(history, 9)))


if __name__ == "__main__":
    main()
