"""第 5.2 课练习：用 LangGraph 搭一张带条件边的图。

LangGraph 的三个核心概念，练习里各占一个 TODO：
  1. 节点 = 纯函数，返回 state 的增量
  2. 条件边 = 一个返回"下一个节点名"的函数
  3. 编译 = 把定义变成可执行对象（compile 之后才能 invoke）

需要先安装：pip install 'langgraph>=1,<2'
完成三个 TODO 后运行：
  python3 lessons/5.2-LangGraph基础/exercise/practice.py
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    ticket: str
    category: str
    score: int
    answer: str
    path: Annotated[list[str], operator.add]  # 多个节点写 path 时自动拼接


# ------------------------------------------------------------------ TODO 1
def classify(state: State) -> dict:
    """按关键词分类并打分（确定性规则，便于测试）。

    规则：
    - ticket 含 "发票" 或 "退款" → category="billing", score=80
    - 否则含 "登录" 或 "报错" → category="tech", score=70
    - 否则 → category="manual", score=30
    - 返回 {"category", "score", "path": ["classify"]}
    - state["ticket"] 不是非空字符串 → ValueError
    """
    raise NotImplementedError("请完成 classify")


# ------------------------------------------------------------------ TODO 2
def route(state: State) -> str:
    """条件边：score >= 60 走 "reply"，否则走 "human"。"""
    raise NotImplementedError("请完成 route")


# ------------------------------------------------------------------ TODO 3
def build_graph():
    """搭建并编译图：

    START → classify → (条件边) → reply / human → END
    - classify 节点用 classify 函数，reply/human 节点各自返回 {"path": [...]} 和 answer。
    - reply 的 answer 固定为 "已自动回复"，human 的 answer 为 "转人工"。
    - 条件边用 route，映射 {"reply": "reply", "human": "human"}。
    - 返回 compile() 之后的对象。
    """
    raise NotImplementedError("请完成 build_graph")


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    assert classify({"ticket": "怎么开发票", "path": []})["category"] == "billing"
    assert classify({"ticket": "登录一直报错", "path": []})["score"] == 70
    assert classify({"ticket": "随便问问", "path": []})["category"] == "manual"
    assert classify({"ticket": "怎么开发票", "path": []})["path"] == ["classify"]
    for bad_ticket in ("", "   ", None):
        try:
            classify({"ticket": bad_ticket, "path": []})  # type: ignore[typeddict-item]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_ticket!r}")

    assert route({"score": 80}) == "reply"
    assert route({"score": 60}) == "reply"
    assert route({"score": 59}) == "human"

    app = build_graph()
    result = app.invoke({"ticket": "怎么开发票", "path": []})
    assert result["category"] == "billing"
    assert result["answer"] == "已自动回复"
    assert result["path"] == ["classify", "reply"], result["path"]

    manual = app.invoke({"ticket": "有没有别的办法", "path": []})
    assert manual["category"] == "manual"
    assert manual["answer"] == "转人工"
    assert manual["path"] == ["classify", "human"]

    print("验收通过 ✅")
