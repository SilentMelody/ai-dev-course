"""第 5.6 课练习：生产环境的三件小事。

  1. 截止时间：别让一个慢节点拖垮整条流水线
  2. 脱敏：日志和 trace 里不能出现密钥、手机号、内部路径
  3. 汇总：出问题时能一眼看出是哪个节点、什么状态、花了多久

完成三个 任务 后运行：
  python3 lessons/5.6-生产注意事项/answers/practice.py
"""

from __future__ import annotations

import copy
import math
import re
from collections import Counter
from typing import Any, Callable


# ------------------------------------------------------------------ 任务 1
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
    if type(deadline_s) not in (int, float) or not math.isfinite(deadline_s) or deadline_s <= 0:
        raise ValueError("时限必须为正数")
    if not isinstance(steps, list):
        raise ValueError("steps 必须是列表")
    for step in steps:
        cost = step.get("cost_s") if isinstance(step, dict) else None
        if (type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0
            or not isinstance(step.get("id"), str) or not step["id"].strip() or not callable(step.get("run"))):
            raise ValueError("步骤格式无效")
    started = clock()
    done = []
    for i, step in enumerate(steps):
        if clock() - started + step["cost_s"] > deadline_s:
            return {"status": "deadline", "done": done, "skipped": [s["id"] for s in steps[i:]], "error": None}
        try:
            step["run"]()
        except Exception as exc:
            return {"status": "failed", "done": done, "skipped": [s["id"] for s in steps[i + 1:]], "error": str(exc)}
        done.append(step["id"])
    return {"status": "ok", "done": done, "skipped": [], "error": None}


# ------------------------------------------------------------------ 任务 2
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
    allowed = {"event", "trace_id", "step", "tool", "status", "elapsed_ms", "error_code"}
    result = {}
    for key, value in event.items():
        if key not in allowed:
            continue
        if isinstance(value, str):
            value = re.sub(r"\bsk-[A-Za-z0-9_-]{5,}", "[redacted]", value)
            value = re.sub(r"(?<!\d)1\d{10}(?!\d)", "[phone]", value)
            value = re.sub(r"/(?:Users|home|srv)/[^\s\"'<>]+", "[path]", value)
        result[key] = copy.deepcopy(value)
    return result


# ------------------------------------------------------------------ 任务 3
def rollup(events: list[dict]) -> dict[str, Any]:
    """汇总事件：{"total","by_status","errors","slowest"}。

    - total：事件总数。
    - by_status：{"ok": n, "error": n, ...}，按状态计数。
    - errors：status == "error" 的 event 名称列表（按出现顺序，缺失则用 "unknown"）。
    - slowest：elapsed_ms 最大的事件（原样返回其副本）；没有 elapsed_ms 时为 None。
    - 事件不是字典 → ValueError。
    """
    if any(not isinstance(event, dict) for event in events):
        raise ValueError("事件必须是字典")
    stats = Counter(event.get("status", "unknown") for event in events)
    errors = [event.get("event", "unknown") for event in events if event.get("status") == "error"]
    timed = (event for event in events if "elapsed_ms" in event)
    slowest = max(timed, key=lambda event: event["elapsed_ms"], default=None)
    return {"total": len(events), "by_status": dict(stats), "errors": errors, "slowest": copy.deepcopy(slowest)}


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
