"""第 4.2 课 · 离线事件模型：用固定脚本产生轨迹（不花钱、可复现）。

它不是 Agent，是"轨迹的形状"。先用它把事件 schema 定下来，
再去跑 react_agent.py，看真实模型如何走进同一个结构。
"""

DATA = {"week1": 12, "week2": 15}


def agent(records):
    for step, key in enumerate(("week1", "week2"), 1):
        value = records.get(key)
        yield {"step": step, "tool": "lookup", "key": key, "observation": value}
        if value is None:
            yield {"status": "insufficient", "missing": key}
            return
    delta = records["week2"] - records["week1"]
    yield {"step": 3, "tool": "difference", "observation": delta}
    yield {"status": "complete", "delta": delta}


if __name__ == "__main__":
    for records in (DATA, {"week1": 12}):
        print(*agent(records), sep="\n")
