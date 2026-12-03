"""第 4.2 课练习：实现一个可测试的 Agent 循环。

本练习不调用真实 API。ScriptedModel 按脚本返回"模型决策"，让你专注于
真实 Agent 里最容易出错、也最值得写单元测试的三件事：

  1. 决策必须校验后才能执行 —— 模型输出是不可信输入，不是函数调用。
  2. 每一步都要留下可审计事件 —— 前端要拿它渲染轨迹，审计要拿它复盘。
  3. 预算耗尽必须降级 —— 返回 limit 状态，绝不编一个答案。

完成三个 任务 后运行：
  python3 lessons/4.2-ReAct模式/answers/practice.py

先看 examples/react_agent.py 跑一遍真实模型，再回来做这题：真实模型会并行
发两个 tool_call、会传错参数、会在工具报错后改口 —— 这些都要被这里的三条契约挡住。
"""

from __future__ import annotations

import copy
import json
from typing import Any, Callable

RECORDS = {"week1": 12, "week2": 15}

# 工具的"服务端事实"：模型能看到的 schema 只是提示，这里才是校验依据。
TOOL_SPECS: dict[str, dict[str, Any]] = {
    "week_records": {"required": {"week": str}, "enum": {"week": set(RECORDS)}},
    "difference": {"required": {"a": int, "b": int}, "enum": {}},
}


class ScriptedModel:
    """按脚本返回决策的假模型。真实模型换成 HTTP 调用即可，循环逻辑不变。"""

    def __init__(self, decisions: list[dict[str, Any]]) -> None:
        self.decisions = list(decisions)
        self.calls: list[list[dict[str, Any]]] = []

    def __call__(self, history: list[dict[str, Any]]) -> dict[str, Any]:
        self.calls.append(copy.deepcopy(history))
        if self.decisions:
            return copy.deepcopy(self.decisions.pop(0))
        return {"type": "finish", "answer": "脚本已耗尽"}


def _is_int(value: Any) -> bool:
    return type(value) is int  # bool 是 int 的子类，必须排除


# ------------------------------------------------------------------ 任务 1
def validate_decision(raw: Any) -> dict[str, Any]:
    """把模型给的决策校验成可信对象，任何不合规都抛 ValueError。

    要求：
    - raw 必须是字典。
    - type 只能是 "tool" 或 "finish"。
    - tool 决策：键恰好是 {"type", "tool", "args"}；tool 在 TOOL_SPECS 中；
      args 是字典，键恰好等于该工具的 required 键；每个值类型匹配；
      有 enum 的工具，参数值必须在 enum 里。
    - finish 决策：键恰好是 {"type", "answer"}；answer 是去掉首尾空白后非空的字符串。
    - 返回规范化后的新字典（只含允许的键），不修改 raw。
    - 错误信息里要带上是哪个字段不合法，方便排查（不要只抛 ValueError("bad")）。
    """
    if not isinstance(raw, dict):
        raise ValueError("决策必须为对象")
    kind = raw.get("type")
    if kind == "finish":
        text = raw.get("answer")
        if raw.keys() != {"type", "answer"} or not isinstance(text, str) or not text.strip():
            raise ValueError("finish.answer 必须为非空字符串")
        return {"type": "finish", "answer": text.strip()}
    if kind != "tool" or raw.keys() != {"type", "tool", "args"}:
        raise ValueError("无效的 type 或工具决策字段")
    tool, args = raw["tool"], raw["args"]
    if not isinstance(tool, str) or tool not in TOOL_SPECS:
        raise ValueError("未知 tool")
    spec = TOOL_SPECS[tool]
    if not isinstance(args, dict) or args.keys() != spec["required"].keys():
        raise ValueError("args 字段不匹配")
    for name, expected in spec["required"].items():
        value = args[name]
        if (not _is_int(value) if expected is int else not isinstance(value, expected)):
            raise ValueError(f"args.{name} 类型错误")
        if name in spec["enum"] and value not in spec["enum"][name]:
            raise ValueError(f"args.{name} 值无效")
    return {"type": "tool", "tool": tool, "args": args.copy()}


# ------------------------------------------------------------------ 任务 2
def append_event(
    trace: list[dict[str, Any]],
    step: int,
    decision: dict[str, Any],
    observation: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """把一次决策 + 观察追加成审计事件，返回新列表，且不修改任何输入。

    事件字段白名单（多余字段一律丢弃，例如模型自带的 reasoning）：
    - 工具事件：{"step", "type": "tool", "tool", "args", "status", "observation"}
      status 由 observation["ok"] 决定："ok" 或 "error"。
    - 结束事件：{"step", "type": "finish", "status": "ok", "answer"}

    要求：
    - step 必须是正整数，且大于 trace 中已有的最大 step（事件必须单调）。
    - 深拷贝：改返回值不能影响 trace、decision、observation。
    """
    if type(step) is not int or step <= max((item["step"] for item in trace), default=0):
        raise ValueError("step 必须是递增正整数")
    if decision["type"] == "tool":
        if not isinstance(observation, dict) or type(observation.get("ok")) is not bool:
            raise ValueError("observation 缺少布尔型 ok")
        event = {
            "step": step, "type": "tool", "tool": decision["tool"], "args": decision["args"],
            "status": "ok" if observation["ok"] else "error", "observation": observation,
        }
    elif decision["type"] == "finish":
        event = {"step": step, "type": "finish", "status": "ok", "answer": decision["answer"]}
    else:
        raise ValueError("未知事件类型")
    return copy.deepcopy([*trace, event])


# ------------------------------------------------------------------ 任务 3
def run_loop(
    model: Callable[[list[dict[str, Any]]], dict[str, Any]],
    tools: dict[str, Callable[[dict[str, Any]], dict[str, Any]]],
    max_steps: int = 5,
) -> dict[str, Any]:
    """执行 Agent 循环，返回 {"status", "answer", "trace", "steps"}。

    要求：
    - 每一轮：调用 model(history) 拿决策 → validate_decision →
      工具决策则执行 tools[tool](args)，把结果作为 observation 回填 history；
      结束决策则直接返回 status="answered"。
    - 每轮恰好产生一个事件（工具决策一个 tool 事件，结束决策一个 finish 事件）。
    - 工具抛任何异常都不能让循环崩掉：转成 {"ok": False, "error": ..., "message": ...}
      作为 observation 回填，让模型有机会改正。
    - model 返回非法决策时抛 ValueError（开发期要炸出来，不要静默吞掉）。
    - 历史里回填 tool 结果时使用 {"role": "tool", "content": json.dumps(...)}，
      让下一轮模型能看到观察结果。
    - max_steps 必须为正整数，否则抛 ValueError。
    - 预算耗尽返回 {"status": "limit", "answer": None, ...}，不许编答案。
    """
    if type(max_steps) is not int or max_steps <= 0:
        raise ValueError("max_steps 必须是正整数")
    history, trace = [], []
    for step in range(1, max_steps + 1):
        decision = validate_decision(model(copy.deepcopy(history)))
        if decision["type"] == "finish":
            trace = append_event(trace, step, decision)
            return {"status": "answered", "answer": decision["answer"], "trace": trace, "steps": step}
        try:
            observation = tools[decision["tool"]](decision["args"].copy())
            if not isinstance(observation, dict) or type(observation.get("ok")) is not bool:
                raise ValueError("工具结果必须带布尔型 ok")
            content = json.dumps(observation, ensure_ascii=False, allow_nan=False)
        except Exception as exc:
            observation = {"ok": False, "error": type(exc).__name__, "message": str(exc)}
            content = json.dumps(observation, ensure_ascii=False)
        history.extend([
            {"role": "assistant", "content": json.dumps(decision, ensure_ascii=False)},
            {"role": "tool", "content": content},
        ])
        trace = append_event(trace, step, decision, observation)
    return {"status": "limit", "answer": None, "trace": trace, "steps": max_steps}


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    tools = {
        "week_records": lambda args: {"ok": True, "result": {"week": args["week"],
                                                             "borrowed": RECORDS[args["week"]]}},
        "difference": lambda args: {"ok": True, "result": {"difference": args["a"] - args["b"]}},
    }

    # 正常路径：两次查询 + 一次计算 + 收尾
    model = ScriptedModel([
        {"type": "tool", "tool": "week_records", "args": {"week": "week1"}},
        {"type": "tool", "tool": "week_records", "args": {"week": "week2"}},
        {"type": "tool", "tool": "difference", "args": {"a": 15, "b": 12}},
        {"type": "finish", "answer": "两周相差 3 本。"},
    ])
    result = run_loop(model, tools)
    assert result["status"] == "answered", result
    assert result["answer"] == "两周相差 3 本。"
    assert result["steps"] == 4, result["steps"]
    assert [event["type"] for event in result["trace"]] == ["tool", "tool", "tool", "finish"]
    assert result["trace"][2]["observation"]["result"]["difference"] == 3

    # 预算耗尽：必须在 max_steps 停下，且没有答案
    limited = run_loop(
        ScriptedModel([{"type": "tool", "tool": "week_records", "args": {"week": "week1"}}] * 10),
        tools, max_steps=2,
    )
    assert limited["status"] == "limit", limited
    assert limited["answer"] is None
    assert limited["steps"] == 2

    # 工具报错后模型改口：错误要变成 observation，循环要继续
    def broken(args: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("上游超时")

    recovered = run_loop(
        ScriptedModel([
            {"type": "tool", "tool": "week_records", "args": {"week": "week1"}},
            {"type": "finish", "answer": "查询失败，无法回答。"},
        ]),
        {"week_records": broken}, max_steps=3,
    )
    assert recovered["status"] == "answered"
    assert recovered["trace"][0]["status"] == "error"
    assert "上游超时" in recovered["trace"][0]["observation"]["message"]

    # 非法决策必须炸出来
    for bad in (
        {"type": "tool", "tool": "nope", "args": {}},
        {"type": "tool", "tool": "week_records", "args": {"week": "week3"}},
        {"type": "tool", "tool": "week_records", "args": {}},
        {"type": "finish", "answer": "   "},
        {"type": "finish", "answer": "x", "extra": 1},
        {"type": "think"},
        "not a dict",
    ):
        try:
            validate_decision(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad!r}")

    # 事件白名单 + 不可变
    decision = {"type": "tool", "tool": "week_records", "args": {"week": "week1"},
                "reasoning": "内部推理不该进审计事件"}
    observation = {"ok": True, "result": {"week": "week1", "borrowed": 12}}
    original_trace: list[dict[str, Any]] = []
    trace = append_event(original_trace, 1, decision, observation)
    assert original_trace == [], "不得原地修改 trace"
    assert "reasoning" not in trace[0], "多余字段必须丢弃"
    assert decision["args"] == {"week": "week1"}, "不得原地修改 decision"
    assert trace[0]["status"] == "ok"
    trace[0]["observation"]["result"]["borrowed"] = 999
    assert observation["result"]["borrowed"] == 12, "必须深拷贝"

    # step 单调
    try:
        append_event(trace, 1, decision, observation)
    except ValueError:
        pass
    else:
        raise AssertionError("重复 step 应当拒绝")

    # 非法预算
    for bad_steps in (0, -1):
        try:
            run_loop(ScriptedModel([]), tools, max_steps=bad_steps)
        except ValueError:
            pass
        else:
            raise AssertionError("max_steps 必须为正整数")

    print("验收通过 ✅")
