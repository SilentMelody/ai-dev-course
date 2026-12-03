"""第 4.4 课练习：预算账本与降级。

不调用真实 API。用脚本化轨迹模拟一次"查不到结果还一直查"的循环，你实现
循环能安全停下来所必需的三件事：

  1. Budget        —— 多维度记账，越界时给出**具体**原因
  2. should_stop   —— 按优先级判断该不该停（难点是边界：正好用完算不算超）
  3. finalize      —— 按停止原因做降级：可以少答，绝不编答案

完成 任务 后运行：
  python3 lessons/4.4-循环与终止/answers/practice.py
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Any, Callable

REASONS = ("max_steps", "max_tool_calls", "max_tokens", "max_seconds",
           "duplicate_calls", "no_progress")


class BudgetExceeded(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# ------------------------------------------------------------------ 任务 1
@dataclass
class Budget:
    """四个维度独立计数。语义：**正好用完仍然可用，再消耗一次才越界。**

    构造时校验：max_steps / max_tool_calls / max_tokens 必须是正整数，
    max_seconds 必须是正数；否则 ValueError。

    __post_init__：把 started 设为 clock() 的当前值。

    consume(kind, amount=1)：
      - kind ∈ {"steps","tool_calls","tokens"}，否则 ValueError。
      - amount 必须是非负整数（bool 不算整数），否则 ValueError。
      - 若当前值 + amount > 上限，抛 BudgetExceeded(对应 reason)，**且不写入计数**；
      - 否则累加并返回累加后的值。

    check_time()：用注入的 clock 计算经过秒数；超过 max_seconds 抛
    BudgetExceeded("max_seconds")。正好等于不算超。

    snapshot()：返回 {"steps", "tool_calls", "tokens", "elapsed_s"}，
    elapsed_s 保留两位小数。
    """

    max_steps: int = 4
    max_tool_calls: int = 5
    max_tokens: int = 4000
    max_seconds: float = 45.0
    clock: Callable[[], float] = field(default=lambda: 0.0)

    steps: int = 0
    tool_calls: int = 0
    tokens: int = 0
    started: float = field(init=False, default=0.0)

    def __post_init__(self) -> None:
        for limit in (self.max_steps, self.max_tool_calls, self.max_tokens):
            if type(limit) is not int or limit <= 0:
                raise ValueError("计数上限必须为正整数")
        if type(self.max_seconds) not in (int, float) or not math.isfinite(self.max_seconds) or self.max_seconds <= 0:
            raise ValueError("时间上限必须为有限正数")
        self.started = self.clock()

    def consume(self, kind: str, amount: int = 1) -> int:
        if kind not in ("steps", "tool_calls", "tokens") or type(amount) is not int or amount < 0:
            raise ValueError("无效预算类型或用量")
        limit = f"max_{kind}"
        total = getattr(self, kind) + amount
        if total > getattr(self, limit):
            raise BudgetExceeded(limit)
        setattr(self, kind, total)
        return total

    def check_time(self) -> None:
        if self.clock() - self.started > self.max_seconds:
            raise BudgetExceeded("max_seconds")

    def snapshot(self) -> dict[str, Any]:
        return {
            "steps": self.steps, "tool_calls": self.tool_calls, "tokens": self.tokens,
            "elapsed_s": round(self.clock() - self.started, 2),
        }


# ------------------------------------------------------------------ 任务 2
def should_stop(budget: Budget, recent_calls: list[tuple[str, str]],
                no_progress_steps: int) -> str | None:
    """返回停止原因，或 None 表示可以继续。

    规则（按优先级从高到低，命中即返回）：
    1. recent_calls 中任意 (工具, 参数) 组合出现 >= 2 次 → "duplicate_calls"
    2. no_progress_steps >= 2 → "no_progress"（连续两步没有新增证据）
    3. budget.steps >= max_steps → "max_steps"
    4. budget.tool_calls >= max_tool_calls → "max_tool_calls"
    5. budget.tokens >= max_tokens → "max_tokens"
    6. budget.check_time() 抛错 → "max_seconds"
    7. 否则 None

    要求：不得修改 budget 或 recent_calls。
    """
    if len(set(recent_calls)) < len(recent_calls):
        return "duplicate_calls"
    if no_progress_steps >= 2:
        return "no_progress"
    for kind in ("steps", "tool_calls", "tokens"):
        limit = f"max_{kind}"
        if getattr(budget, kind) >= getattr(budget, limit):
            return limit
    try:
        budget.check_time()
    except BudgetExceeded as exc:
        return exc.reason
    return None


# ------------------------------------------------------------------ 任务 3
def finalize(trace: list[dict[str, Any]], reason: str | None) -> dict[str, Any]:
    """把轨迹收尾成给调用方的结果，返回新字典，不修改 trace。

    - reason 为 None：找 trace 中最后一个 type=="finish" 的事件，
      返回 {"status": "answered", "answer": ..., "evidence": [...]}；
      找不到 finish 事件时抛 ValueError（状态和轨迹不一致要炸出来）。
    - reason 为 "max_steps" / "max_tool_calls" / "max_tokens" / "max_seconds"：
      返回 {"status": "limit", "answer": None, "reason": reason, "evidence": [...]}。
    - reason 为 "duplicate_calls" / "no_progress"：
      返回 {"status": "blocked", "answer": None, "reason": reason, "evidence": [...]}。
    - reason 不在 REASONS 中：抛 ValueError。
    - evidence：只取 type=="tool"、status=="ok"、observation 里 results 非空的事件，
      提取 [{"tool", "args", "results"}]，深拷贝。
    - **任何非 answered 状态都不能给答案**（answer 必须是 None）。
      这是"宁可少答，不可编答案"的硬约束。
    """
    evidence = []
    for event in trace:
        if event.get("type") == "tool" and event.get("status") == "ok":
            results = (event.get("observation") or {}).get("results")
            if results:
                evidence.append(copy.deepcopy({"tool": event["tool"], "args": event["args"], "results": results}))
    if reason is None:
        for event in reversed(trace):
            if event.get("type") == "finish":
                return {"status": "answered", "answer": event["answer"], "evidence": evidence}
        raise ValueError("轨迹中没有结束事件")
    if reason not in REASONS:
        raise ValueError(f"未知停止原因：{reason}")
    status = "blocked" if reason in ("duplicate_calls", "no_progress") else "limit"
    return {"status": status, "answer": None, "reason": reason, "evidence": evidence}


# ------------------------------------------------------------------ 验收


def event(step: int, *, kind: str = "tool", status: str = "ok",
          results: list[dict[str, Any]] | None = None, answer: str | None = None) -> dict[str, Any]:
    if kind == "finish":
        return {"step": step, "type": "finish", "status": "ok", "answer": answer}
    return {"step": step, "type": "tool", "tool": "search_docs", "args": {"query": f"q{step}"},
            "status": status, "observation": {"ok": status == "ok",
                                              "results": results if results is not None else []}}


if __name__ == "__main__":
    # ---------- Budget：边界与校验
    now = [0.0]
    budget = Budget(max_steps=2, max_tool_calls=2, max_tokens=100, max_seconds=10,
                    clock=lambda: now[0])
    assert budget.consume("steps") == 1
    assert budget.consume("steps") == 2          # 正好用完，仍可用
    try:
        budget.consume("steps")                  # 再消耗一次才越界
    except BudgetExceeded as error:
        assert error.reason == "max_steps"
    else:
        raise AssertionError("应当越界")
    assert budget.steps == 2, "越界时不得写入计数"

    for bad in (0, -1):
        try:
            Budget(max_steps=bad)
        except ValueError:
            pass
        else:
            raise AssertionError("max_steps 必须为正整数")
    try:
        Budget(max_seconds=0)
    except ValueError:
        pass
    else:
        raise AssertionError("max_seconds 必须为正数")
    for bad_amount in (True, -1, 1.5):
        try:
            budget.consume("tokens", bad_amount)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 amount 应拒绝：{bad_amount!r}")
    try:
        budget.consume("unknown")
    except ValueError:
        pass
    else:
        raise AssertionError("非法 kind 应拒绝")

    now[0] = 10.0
    assert budget.snapshot()["elapsed_s"] == 10.0
    try:
        budget.check_time()                      # 正好等于上限不算超
    except BudgetExceeded:
        raise AssertionError("正好等于 max_seconds 不应越界") from None
    now[0] = 10.5
    try:
        budget.check_time()
    except BudgetExceeded as error:
        assert error.reason == "max_seconds"

    # ---------- should_stop：优先级
    fresh = Budget(clock=lambda: 0.0)
    assert should_stop(fresh, [], 0) is None
    assert should_stop(fresh, [("a", "{}"), ("a", "{}")], 0) == "duplicate_calls"
    assert should_stop(fresh, [("a", "{}")], 2) == "no_progress"
    assert should_stop(fresh, [("a", "{}"), ("a", "{}")], 2) == "duplicate_calls", "重复优先于无进展"

    used = Budget(max_steps=1, clock=lambda: 0.0)
    used.steps = 1
    assert should_stop(used, [], 0) == "max_steps"
    assert should_stop(used, [("a", "{}"), ("a", "{}")], 0) == "duplicate_calls", "重复优先于预算"

    later = [0.0]
    slow = Budget(max_seconds=1, clock=lambda: later[0])
    later[0] = 5.0
    assert should_stop(slow, [], 0) == "max_seconds"

    # ---------- finalize：三种降级
    trace = [event(1, results=[{"id": "d1", "text": "退款原路返回"}]),
             event(2, status="error", results=[]),
             event(3, results=[]),
             event(4, kind="finish", answer="无法回答")]

    answered = finalize(trace, None)
    assert answered["status"] == "answered" and answered["answer"] == "无法回答"
    assert len(answered["evidence"]) == 1, "只收成功且有结果的观察"

    for reason, status in (("max_steps", "limit"), ("max_tool_calls", "limit"),
                           ("max_tokens", "limit"), ("max_seconds", "limit"),
                           ("duplicate_calls", "blocked"), ("no_progress", "blocked")):
        result = finalize(trace, reason)
        assert result["status"] == status, (reason, result)
        assert result["reason"] == reason
        assert result["answer"] is None, "非 answered 不许给答案"
        assert len(result["evidence"]) == 1

    # 深拷贝：改结果不影响原轨迹
    result = finalize(trace, "max_steps")
    result["evidence"][0]["results"][0]["text"] = "篡改"
    assert trace[0]["observation"]["results"][0]["text"] == "退款原路返回"

    for bad in ("unknown", "Max_Steps"):
        try:
            finalize(trace, bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 reason 应拒绝：{bad!r}")
    try:
        finalize([event(1)], None)
    except ValueError:
        pass
    else:
        raise AssertionError("没有 finish 事件却要求 answered，应当报错")

    print("验收通过 ✅")
