"""第 5.6 课练习：生产环境的三件小事。

  1. 截止时间：别让一个慢节点拖垮整条流水线
  2. 脱敏：日志和 trace 里不能出现密钥、手机号、内部路径
  3. 汇总：出问题时能一眼看出是哪个节点、什么状态、花了多久

完成三个 TODO 后运行：
  python3 lessons/5.6-生产注意事项/exercise/practice.py
"""

from __future__ import annotations

import re
from typing import Any, Callable


# ------------------------------------------------------------------ TODO 1
def run_with_deadline(steps: list[dict], deadline_s: float,
                      clock: Callable[[], float]) -> dict[str, Any]:
    """按顺序执行步骤，超时或失败就停，返回 {"status","done","skipped","error"}。

    steps 每项：{"id": str, "cost_s": float >= 0, "run": callable}。
    规则：
    - deadline_s 必须 > 0；steps 结构非法 → ValueError。
    - 每一步开始前检查：已用时间 + 该步 cost_s > deadline_s → 不再执行，
      status="deadline"，剩余步骤 id 放进 skipped（含当前这一步）。
    - run() 抛异常 → status="failed"，记录 error 字符串，后续步骤进 skipped。
    - 全部完成 → status="ok"，skipped=[]。
    - done 记录已执行步骤的 id（按顺序）。
    """
    raise NotImplementedError("请完成 run_with_deadline")


# ------------------------------------------------------------------ TODO 2
def redact(event: dict) -> dict:
    """返回脱敏后的新字典，不修改输入。

    规则：
    - 只保留白名单键：event、trace_id、step、tool、status、elapsed_ms、error_code。
    - 其余键丢弃。
    - 字符串值中的疑似密钥（sk- 开头、长度 >= 8）替换为 "[redacted]"。
    - 字符串值中的手机号（1 开头的 11 位数字）替换为 "[phone]"。
    - 字符串值中的 Unix 绝对路径（/Users/...、/home/...、/srv/...）替换为 "[path]"。
    - 非字符串值原样复制。
    """
    raise NotImplementedError("请完成 redact")


# ------------------------------------------------------------------ TODO 3
def rollup(events: list[dict]) -> dict[str, Any]:
    """汇总事件：{"total","by_status","errors","slowest"}。

    - total：事件总数。
    - by_status：{"ok": n, "error": n, ...}，按状态计数。
    - errors：status == "error" 的 event 名称列表（按出现顺序，缺失则用 "unknown"）。
    - slowest：elapsed_ms 最大的事件（原样返回其副本）；没有 elapsed_ms 时为 None。
    - 事件不是字典 → ValueError。
    """
    raise NotImplementedError("请完成 rollup")


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    now = [0.0]

    def step(step_id: str, cost: float, fail: bool = False):
        def run() -> None:
            now[0] += cost
            if fail:
                raise RuntimeError("boom")
        return {"id": step_id, "cost_s": cost, "run": run}

    result = run_with_deadline([step("a", 1), step("b", 2), step("c", 3)],
                               deadline_s=10, clock=lambda: now[0])
    assert result["status"] == "ok" and result["done"] == ["a", "b", "c"]
    assert result["skipped"] == [] and result["error"] is None

    now[0] = 0.0
    tight = run_with_deadline([step("a", 4), step("b", 4), step("c", 4)],
                              deadline_s=6, clock=lambda: now[0])
    assert tight["status"] == "deadline"
    assert tight["done"] == ["a"] and tight["skipped"] == ["b", "c"]

    now[0] = 0.0
    failing = run_with_deadline([step("a", 1), step("b", 1, fail=True), step("c", 1)],
                                deadline_s=10, clock=lambda: now[0])
    assert failing["status"] == "failed"
    assert failing["done"] == ["a"] and failing["skipped"] == ["c"]
    assert "boom" in failing["error"]

    try:
        run_with_deadline([step("a", 1)], deadline_s=0, clock=lambda: 0)
    except ValueError:
        pass
    else:
        raise AssertionError("deadline 必须为正")

    # ---------- redact
    raw = {"event": "tool_call", "trace_id": "t1", "step": 1, "tool": "refund",
           "status": "ok", "elapsed_ms": 12, "prompt": "sk-abcdef123456",
           "phone": "13812345678", "path": "/Users/lizhihao/secret/config.py",
           "nested": {"a": 1}, "error_code": "ok"}
    clean = redact(raw)
    assert set(clean) == {"event", "trace_id", "step", "tool", "status", "elapsed_ms", "error_code"}
    assert "prompt" not in clean and "nested" not in clean
    assert raw["phone"] == "13812345678", "不得修改输入"

    masked = redact({"event": "e", "trace_id": "t", "error_code": "sk-abcdef123456",
                     "status": "13812345678", "tool": "/Users/x/y.py"})
    assert masked["error_code"] == "[redacted]"
    assert masked["status"] == "[phone]"
    assert masked["tool"] == "[path]"

    # ---------- rollup
    events = [
        {"event": "retrieve", "status": "ok", "elapsed_ms": 30},
        {"event": "complete", "status": "ok", "elapsed_ms": 120},
        {"event": "tool", "status": "error", "elapsed_ms": 5},
        {"status": "error"},
    ]
    report = rollup(events)
    assert report["total"] == 4
    assert report["by_status"] == {"ok": 2, "error": 2}
    assert report["errors"] == ["tool", "unknown"]
    assert report["slowest"]["event"] == "complete"
    assert rollup([]) == {"total": 0, "by_status": {}, "errors": [], "slowest": None}
    try:
        rollup(["nope"])  # type: ignore[list-item]
    except ValueError:
        pass
    else:
        raise AssertionError("非字典事件应拒绝")

    print("验收通过 ✅")
