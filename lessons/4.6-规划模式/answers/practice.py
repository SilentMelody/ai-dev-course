"""第 4.6 课练习：规划的三个基础能力。

  1. toposort  —— 依赖排序（也是"这个计划是否可行"的第一道检查）
  2. replan    —— 某步失败后，把它的下游一起摘掉
  3. critical_path_duration —— 哪条链决定总时长（并行优化的依据）

完成三个 任务 后运行：
  python3 lessons/4.6-规划模式/answers/practice.py
"""

from __future__ import annotations

import copy
import math
from graphlib import CycleError, TopologicalSorter


# ------------------------------------------------------------------ 任务 1
def toposort(tasks: dict[str, list[str]]) -> list[str]:
    """返回一个合法的执行顺序（依赖在前）。

    要求：
    - tasks 的键是步骤名，值是该步骤依赖的步骤名列表。
    - 依赖不存在的步骤 → ValueError。
    - 存在环 → ValueError（信息里带上环上的步骤）。
    - 同一时刻有多个可选步骤时，按 tasks 的**定义顺序**选取，保证结果可复现。
    - 空字典返回 []。
    - 不修改 tasks。
    """
    for name, dependencies in tasks.items():
        missing = set(dependencies).difference(tasks)
        if missing:
            raise ValueError(f"{name} 依赖未定义步骤：{', '.join(sorted(missing))}")
    # 先检测环，异常会返回一条确实参与循环的依赖路径。
    try:
        TopologicalSorter(tasks).prepare()
    except CycleError as exc:
        raise ValueError("循环依赖：" + " → ".join(exc.args[1])) from exc
    result, done = [], set()
    while len(done) < len(tasks):
        ready = next(name for name, dependencies in tasks.items() if name not in done and done.issuperset(dependencies))
        result.append(ready)
        done.add(ready)
    return result


# ------------------------------------------------------------------ 任务 2
def replan(tasks: dict[str, list[str]], failed: str) -> dict[str, list[str]]:
    """失败后重新规划：删掉失败步骤及其所有下游，返回新字典。

    要求：
    - failed 必须在 tasks 中，否则 ValueError。
    - "下游"是传递闭包：直接或间接依赖 failed 的步骤全部删除。
    - 返回的新字典保持原定义顺序，值是原列表的深拷贝。
    - 不修改 tasks。
    """
    if failed not in tasks:
        raise ValueError("失败步骤不存在")
    removed = {failed}
    while True:
        downstream = {name for name, dependencies in tasks.items() if removed.intersection(dependencies)}
        if downstream <= removed:
            break
        removed.update(downstream)
    return {name: list(dependencies) for name, dependencies in tasks.items() if name not in removed}


# ------------------------------------------------------------------ 任务 3
def critical_path_duration(tasks: dict[str, list[str]], durations: dict[str, float]) -> float:
    """返回关键路径的总时长（并行依赖下，决定整体完成时间的那条链）。

    假设：一个步骤只要依赖都完成就可以立刻开始；durations 单位为秒。
    要求：
    - tasks 与 durations 的键集合必须一致，否则 ValueError。
    - 依赖不存在 / 有环 / 时长为负 → ValueError。
    - 空计划返回 0.0。
    - 返回 float。
    """
    if tasks.keys() != durations.keys() or any(
        type(value) not in (int, float) or not math.isfinite(value) or value < 0 for value in durations.values()
    ):
        raise ValueError("步骤和时长必须一一对应，且时长非负")
    finish_at = {}
    for name in toposort(tasks):
        start = max((finish_at[dependency] for dependency in tasks[name]), default=0.0)
        finish_at[name] = start + durations[name]
    return float(max(finish_at.values(), default=0.0))


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    plan = {"collect": [], "calc": ["collect"], "draft": ["calc"], "review": ["draft"],
            "publish": ["review"], "notify": ["collect"]}

    order = toposort(plan)
    assert order.index("collect") < order.index("calc") < order.index("draft")
    assert order.index("notify") > order.index("collect")
    assert set(order) == set(plan)
    assert order == ["collect", "calc", "draft", "review", "publish", "notify"], order
    assert toposort({}) == []

    # 并行：同一时刻按定义顺序
    parallel = {"b": [], "a": [], "c": ["a", "b"]}
    assert toposort(parallel) == ["b", "a", "c"]

    for bad in ({"a": ["missing"]}, {"a": ["b"], "b": ["a"]}, {"a": ["a"]}):
        try:
            toposort(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")
    plan_copy = copy.deepcopy(plan)
    toposort(plan)
    assert plan == plan_copy, "不得修改输入"

    # ---------- replan
    replanned = replan(plan, "calc")
    assert set(replanned) == {"collect", "notify"}, replanned
    assert replanned == {"collect": [], "notify": ["collect"]}
    assert set(replan(plan, "notify")) == {"collect", "calc", "draft", "review", "publish"}
    assert replan(plan, "publish") == {"collect": [], "calc": ["collect"],
                                       "draft": ["calc"], "review": ["draft"],
                                       "notify": ["collect"]}
    try:
        replan(plan, "nope")
    except ValueError:
        pass
    else:
        raise AssertionError("未知步骤应拒绝")

    # ---------- critical_path
    durations = {"collect": 10, "calc": 5, "draft": 20, "review": 30, "publish": 5, "notify": 2}
    # collect(10) → calc(5) → draft(20) → review(30) → publish(5) = 70
    assert critical_path_duration(plan, durations) == 70.0
    assert critical_path_duration({}, {}) == 0.0
    assert critical_path_duration({"a": []}, {"a": 3.5}) == 3.5
    diamond = {"a": [], "b": ["a"], "c": ["a"], "d": ["b", "c"]}
    assert critical_path_duration(diamond, {"a": 1, "b": 5, "c": 9, "d": 1}) == 11.0

    try:
        critical_path_duration(plan, {"collect": 1})
    except ValueError:
        pass
    else:
        raise AssertionError("键集合不一致应拒绝")
    try:
        critical_path_duration(plan, {**durations, "calc": -1})
    except ValueError:
        pass
    else:
        raise AssertionError("负时长应拒绝")

    print("验收通过 ✅")
