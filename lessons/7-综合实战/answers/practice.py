"""阶段 7 练习：把一次完整评估变成可交付的报告。

毕业项目的"评估报告"不是截图，而是三个可复现的东西：
  1. aggregate —— 指标怎么算（通过率、p95、成本）
  2. compare   —— 基线 vs 候选，逐样本看修复与回归
  3. render    —— 一份能贴进 README 的表格

完成三个 任务 后运行：
  python3 lessons/7-综合实战/answers/practice.py
"""

from __future__ import annotations

import math
from typing import Any


# ------------------------------------------------------------------ 任务 1
def aggregate(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """汇总一次运行。

    run：{"case_id": str, "passed": bool, "latency_ms": float >= 0,
          "cost": float >= 0, "tokens": int >= 0}
    返回 {"n","pass_rate","p95_latency_ms","total_cost","total_tokens"}。
    要求：
    - runs 为空 → ValueError；字段缺失/类型错/负数 → ValueError。
    - pass_rate 保留 4 位小数；total_cost 保留 6 位。
    - p95：对 latency_ms 升序排序，取第 ceil(0.95 * n) 个（1-based）。
    """
    if not isinstance(runs, list) or not runs:
        raise ValueError("运行记录不能为空")
    for run in runs:
        if (not isinstance(run, dict) or not isinstance(run.get("case_id"), str) or not run["case_id"].strip()
            or type(run.get("passed")) is not bool or type(run.get("tokens")) is not int or run["tokens"] < 0):
            raise ValueError("运行记录字段无效")
        for key in ("latency_ms", "cost"):
            value = run.get(key)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{key} 必须为有限非负数")
    n = len(runs)
    latencies = sorted(run["latency_ms"] for run in runs)
    return {
        "n": n,
        "pass_rate": round(sum(run["passed"] for run in runs) / n, 4),
        "p95_latency_ms": latencies[math.ceil(0.95 * n) - 1],
        "total_cost": round(math.fsum(run["cost"] for run in runs), 6),
        "total_tokens": sum(run["tokens"] for run in runs),
    }


# ------------------------------------------------------------------ 任务 2
def compare(baseline: dict[str, bool], candidate: dict[str, bool]) -> dict[str, Any]:
    """逐样本比较两个版本。

    返回 {"fixed": [...], "regressed": [...], "same": int}：
    - fixed：基线失败、候选通过（按 baseline 的键顺序）。
    - regressed：基线通过、候选失败（按 baseline 的键顺序）。
    - 只在 baseline 里的样本：候选视为未通过（若基线通过则算 regressed）。
    - 只在 candidate 里的样本：忽略（不参与统计）。
    - same = 两边都有且结果相同的样本数。
    """
    fixed, regressed, same = [], [], 0
    for key, before in baseline.items():
        after = candidate.get(key, False)
        if before and not after:
            regressed.append(key)
        elif after and not before:
            fixed.append(key)
        elif key in candidate:
            same += 1
    return {"fixed": fixed, "regressed": regressed, "same": same}


# ------------------------------------------------------------------ 任务 3
def render_report(name: str, summary: dict[str, Any], comparison: dict[str, Any]) -> str:
    """生成 Markdown 报告片段（字符串）。

    格式固定：
      ## <name>
      | 指标 | 值 |
      | --- | --- |
      | 样本数 | <n> |
      | 通过率 | <pass_rate: .2%> |
      | p95 延迟 | <p95_latency_ms> ms |
      | 总成本 | $<total_cost> |
      | 总 token | <total_tokens> |
      | 修复 | <fixed 逗号拼接，空则 -> |
      | 回归 | <regressed 逗号拼接，空则 -> |
    要求：
    - name 非空字符串，否则 ValueError。
    - fixed/regressed 为空时写 "-"。
    - 通过率用两位小数的百分比（例如 0.6667 -> "66.67%"）。
    """
    if not isinstance(name, str) or not name.strip():
        raise ValueError("报告名不能为空")
    fixed = ", ".join(comparison["fixed"]) or "-"
    regressed = ", ".join(comparison["regressed"]) or "-"
    return "\n".join([
        f"## {name}", "| 指标 | 值 |", "| --- | --- |",
        f"| 样本数 | {summary['n']} |", f"| 通过率 | {summary['pass_rate']:.2%} |",
        f"| p95 延迟 | {summary['p95_latency_ms']} ms |",
        f"| 总成本 | ${summary['total_cost']} |", f"| 总 token | {summary['total_tokens']} |",
        f"| 修复 | {fixed} |", f"| 回归 | {regressed} |",
    ])


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    runs = [
        {"case_id": "a", "passed": True, "latency_ms": 100, "cost": 0.001, "tokens": 100},
        {"case_id": "b", "passed": False, "latency_ms": 300, "cost": 0.002, "tokens": 200},
        {"case_id": "c", "passed": True, "latency_ms": 200, "cost": 0.003, "tokens": 300},
    ]
    summary = aggregate(runs)
    assert summary["n"] == 3
    assert summary["pass_rate"] == 0.6667
    assert summary["p95_latency_ms"] == 300
    assert summary["total_cost"] == 0.006
    assert summary["total_tokens"] == 600
    assert aggregate([{"case_id": "x", "passed": True, "latency_ms": 1,
                       "cost": 0, "tokens": 0}])["p95_latency_ms"] == 1

    for bad_runs in ([], [{"case_id": "a"}], [{"case_id": "a", "passed": 1,
                                               "latency_ms": 1, "cost": 0, "tokens": 0}],
                     [{"case_id": "a", "passed": True, "latency_ms": -1,
                       "cost": 0, "tokens": 0}]):
        try:
            aggregate(bad_runs)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_runs}")

    # ---------- compare
    baseline = {"a": True, "b": False, "c": True, "d": True}
    candidate = {"a": True, "b": True, "c": False}
    diff = compare(baseline, candidate)
    assert diff["fixed"] == ["b"]
    assert diff["regressed"] == ["c", "d"], "只在 baseline 的通过样本算回归"
    assert diff["same"] == 1

    # ---------- render
    report = render_report("阶段 7 基线", summary, diff)
    assert "## 阶段 7 基线" in report
    assert "| 样本数 | 3 |" in report
    assert "| 通过率 | 66.67% |" in report, report
    assert "| 修复 | b |" in report
    assert "| 回归 | c, d |" in report

    empty = render_report("空", {"n": 0, "pass_rate": 0, "p95_latency_ms": 0,
                                 "total_cost": 0, "total_tokens": 0},
                          {"fixed": [], "regressed": [], "same": 0})
    assert "| 修复 | - |" in empty and "| 回归 | - |" in empty
    try:
        render_report("", summary, diff)
    except ValueError:
        pass
    else:
        raise AssertionError("空 name 应拒绝")

    print("验收通过 ✅")
