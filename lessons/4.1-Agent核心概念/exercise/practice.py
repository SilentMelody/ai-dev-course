"""第 4.1 课练习：把 Agent 写成一台可审计的状态机。

4.2 会写"模型驱动的循环"，但在那之前必须先把**状态与转移**定死：
  感知 → 决策 → 行动 → 观察 → 再决策 …… → 完成 / 失败

状态机的好处：每次转移都能记日志、能重放、能在前端画出来；
坏处：状态一多就爆炸 —— 所以只保留最小集合。

完成三个 TODO 后运行：
  python3 lessons/4.1-Agent核心概念/exercise/practice.py
"""

from __future__ import annotations

import copy
from typing import Any

STATES = ("new", "planning", "acting", "observing", "done", "failed")

# (当前状态, 事件) -> 新状态
TRANSITIONS: dict[tuple[str, str], str] = {
    ("new", "plan"): "planning",
    ("planning", "act"): "acting",
    ("acting", "observe"): "observing",
    ("observing", "replan"): "planning",
    ("observing", "act"): "acting",
    ("observing", "finish"): "done",
    ("planning", "finish"): "done",
    ("planning", "fail"): "failed",
    ("acting", "fail"): "failed",
    ("observing", "fail"): "failed",
}


# ------------------------------------------------------------------ TODO 1
def transition(status: str, event: str) -> str:
    """返回下一个状态；非法状态/事件/转移一律 ValueError。"""
    raise NotImplementedError("请完成 transition")


# ------------------------------------------------------------------ TODO 2
def apply_event(state: dict[str, Any], event: str, payload: Any = None) -> dict[str, Any]:
    """执行一次状态转移，返回新状态（深拷贝），不修改输入。

    state 结构：{"status": str, "history": list, "evidence": list, "error": str | None}
    要求：
    - 校验 state["status"]、event，按 TRANSITIONS 得到新状态；非法则 ValueError。
    - 已处于 done / failed 时，任何事件都 ValueError（终态不可再转移）。
    - event == "observe" 时：
        * payload 必须是字典，且含布尔型 "ok"；否则 ValueError。
        * ok 为 True：把 payload.get("data") 追加到 evidence。
        * ok 为 False：把 payload.get("error", "unknown") 写入 error（不追加证据）。
    - 其他事件忽略 payload。
    - history 追加 {"event": event, "status": 新状态}（observe 额外带 "ok"）。
    - 返回新字典，包含 status/history/evidence/error 四个键。
    """
    raise NotImplementedError("请完成 apply_event")


# ------------------------------------------------------------------ TODO 3
def summarize(state: dict[str, Any]) -> dict[str, Any]:
    """给前端/日志用的摘要。

    返回 {"status", "steps", "evidence", "last_error", "finished"}：
    - steps = len(history)
    - evidence = len(evidence)
    - last_error = state 的 error（没有则 None）
    - finished = status in ("done", "failed")
    不修改 state。
    """
    raise NotImplementedError("请完成 summarize")


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- transition
    assert transition("new", "plan") == "planning"
    assert transition("planning", "act") == "acting"
    assert transition("acting", "observe") == "observing"
    assert transition("observing", "finish") == "done"
    for bad in (("new", "act"), ("done", "plan"), ("nope", "plan"), ("new", "nope")):
        try:
            transition(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- apply_event
    state: dict[str, Any] = {"status": "new", "history": [], "evidence": [], "error": None}
    state = apply_event(state, "plan")
    assert state["status"] == "planning" and len(state["history"]) == 1
    state = apply_event(state, "act")
    state = apply_event(state, "observe", {"ok": True, "data": {"week1": 12}})
    assert state["status"] == "observing"
    assert state["evidence"] == [{"week1": 12}]
    assert state["history"][-1] == {"event": "observe", "status": "observing", "ok": True}

    acting = apply_event(apply_event({"status": "new", "history": [], "evidence": [], "error": None},
                                     "plan"), "act")
    failed = apply_event(acting, "observe", {"ok": False, "error": "upstream_timeout"})
    assert failed["status"] == "observing"
    assert failed["error"] == "upstream_timeout"
    assert failed["evidence"] == [], "失败不应写入证据"

    done = apply_event(state, "finish")
    assert done["status"] == "done"
    for event in ("plan", "act", "observe", "finish"):
        try:
            apply_event(done, event)
        except ValueError:
            pass
        else:
            raise AssertionError("终态不可再转移")

    original = {"status": "new", "history": [], "evidence": [], "error": None}
    apply_event(original, "plan")
    assert original == {"status": "new", "history": [], "evidence": [], "error": None}, "不得修改输入"

    for bad_payload in (None, "x", {}, {"ok": "yes"}):
        try:
            apply_event(acting, "observe", bad_payload)
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法观察：{bad_payload}")

    # ---------- summarize
    summary = summarize(done)
    assert summary == {"status": "done", "steps": 4, "evidence": 1,
                       "last_error": None, "finished": True}
    assert summarize(original)["finished"] is False

    print("验收通过 ✅")
