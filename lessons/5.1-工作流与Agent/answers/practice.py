"""第 5.1 课练习：什么时候用工作流，什么时候用 Agent，以及工作流自身的校验。

决策口诀：
  步骤和分支都写死了 → 工作流（便宜、可预测、可审计）
  下一步取决于中途看到什么 → Agent（贵、慢、但灵活）
  大部分固定、局部需要判断 → 混合（首选）

完成三个 任务 后运行：
  python3 lessons/5.1-工作流与Agent/answers/practice.py
"""

from __future__ import annotations

from graphlib import CycleError, TopologicalSorter


# ------------------------------------------------------------------ 任务 1
def choose_mode(features: dict[str, bool]) -> str:
    """根据任务特征返回 "workflow" / "agent" / "hybrid"。

    features 必须恰好包含四个布尔键：
      steps_known          步骤是否事先确定
      branches_known       分支条件是否事先确定
      requires_judgment    是否需要在运行时做开放判断
      has_side_effects     是否有写操作（审批/发布/扣款）

    规则（按顺序）：
    1. steps_known 且 branches_known 且 not requires_judgment → "workflow"
    2. not steps_known 且 requires_judgment → "agent"
    3. 其余 → "hybrid"
    has_side_effects 不影响选择，但为 True 时调用方必须加人工审批（提醒，不校验）。
    缺键、多键、非布尔值 → ValueError。
    """
    fields = {"steps_known", "branches_known", "requires_judgment", "has_side_effects"}
    if not isinstance(features, dict) or features.keys() != fields or any(type(value) is not bool for value in features.values()):
        raise ValueError("功能特征必须包含四个布尔项")
    if features["steps_known"] and features["branches_known"] and not features["requires_judgment"]:
        return "workflow"
    if not features["steps_known"] and features["requires_judgment"]:
        return "agent"
    return "hybrid"


# ------------------------------------------------------------------ 任务 2
def validate_workflow(nodes: list[dict]) -> None:
    """校验一个有向图能否作为工作流执行，非法则 ValueError。

    每个节点：{"id": str, "kind": "task"|"decision"|"human", "next": [str]}
    规则：
    - id 非空且唯一；kind 合法；next 是字符串列表。
    - next 中的 id 必须存在。
    - 恰好一个入口（没有前驱的节点），否则 ValueError。
    - 所有节点都必须从入口可达，否则 ValueError（孤立节点通常是配置错误）。
    - 不允许环。
    - decision 节点必须有 2 个及以上后继；human 节点必须有且只有 1 个后继。
    """
    index = {}
    for node in nodes:
        key = node.get("id") if isinstance(node, dict) else None
        if not isinstance(key, str) or not key.strip() or key in index:
            raise ValueError("节点 ID 缺失或重复")
        kind, targets = node.get("kind"), node.get("next")
        if (kind not in ("task", "decision", "human") or not isinstance(targets, list)
            or any(not isinstance(target, str) for target in targets)):
            raise ValueError(f"节点 {key} 的类型或边无效")
        if (kind == "decision" and len(set(targets)) < 2) or (kind == "human" and len(targets) != 1):
            raise ValueError(f"节点 {key} 的后继数量不符")
        index[key] = targets
    destinations = {target for targets in index.values() for target in targets}
    if destinations.difference(index) or len(index.keys() - destinations) != 1:
        raise ValueError("工作流需要唯一入口且所有边必须指向已知节点")
    try:
        TopologicalSorter(index).prepare()
    except CycleError as exc:
        raise ValueError("工作流有环") from exc
    # 有限无环图恰有一个入口时，每个节点回溯前驱都会到达该入口。


# ------------------------------------------------------------------ 任务 3
def simulate(nodes: list[dict], decisions: dict[str, str] | None = None,
             max_steps: int = 20) -> list[str]:
    """按 decisions 走一遍，返回访问到的节点 id 列表（含入口）。

    - 先调用 validate_workflow。
    - decision 节点：取 decisions[id]；没给就用 next[0]；给出的值不在 next 中 → ValueError。
    - 到达没有后继的节点即结束。
    - 超过 max_steps → ValueError（防止配置成环但未被检测到）。
    - decisions 不得修改。
    """
    validate_workflow(nodes)
    if type(max_steps) is not int or max_steps <= 0:
        raise ValueError("max_steps 必须为正整数")
    index = {item["id"]: item for item in nodes}
    targets = {target for node in nodes for target in node["next"]}
    current = next(iter(index.keys() - targets))
    decisions = decisions or {}
    path = []
    for _ in range(max_steps):
        path.append(current)
        node = index[current]
        choices = node["next"]
        if not choices:
            return path
        next_id = decisions.get(current, choices[0]) if node["kind"] == "decision" else choices[0]
        if next_id not in choices:
            raise ValueError(f"{current} 的分支无效")
        current = next_id
    raise ValueError("超过最大步数")


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- choose_mode
    assert choose_mode({"steps_known": True, "branches_known": True,
                        "requires_judgment": False, "has_side_effects": False}) == "workflow"
    assert choose_mode({"steps_known": False, "branches_known": False,
                        "requires_judgment": True, "has_side_effects": False}) == "agent"
    assert choose_mode({"steps_known": True, "branches_known": True,
                        "requires_judgment": True, "has_side_effects": True}) == "hybrid"
    assert choose_mode({"steps_known": False, "branches_known": True,
                        "requires_judgment": False, "has_side_effects": False}) == "hybrid"
    for bad in ({"steps_known": True}, {**{"steps_known": True, "branches_known": True,
                                           "requires_judgment": False, "has_side_effects": False},
                                        "extra": True},
                {"steps_known": 1, "branches_known": True,
                 "requires_judgment": False, "has_side_effects": False}):
        try:
            choose_mode(bad)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- validate_workflow
    good = [{"id": "start", "kind": "task", "next": ["check"]},
            {"id": "check", "kind": "decision", "next": ["auto", "human"]},
            {"id": "auto", "kind": "task", "next": ["done"]},
            {"id": "human", "kind": "human", "next": ["done"]},
            {"id": "done", "kind": "task", "next": []}]
    validate_workflow(good)  # 不抛错

    bad_cases = [
        good + [{"id": "start", "kind": "task", "next": []}],          # 重复 id
        [{"id": "a", "kind": "task", "next": ["nope"]}],               # 悬空引用
        [{"id": "a", "kind": "task", "next": []},
         {"id": "b", "kind": "task", "next": []}],                     # 两个入口
        [{"id": "a", "kind": "task", "next": ["b"]},
         {"id": "b", "kind": "task", "next": ["a"]}],                  # 环
        [{"id": "a", "kind": "decision", "next": ["b"]},
         {"id": "b", "kind": "task", "next": []}],                     # decision 只有 1 个后继
        [{"id": "a", "kind": "human", "next": ["b", "c"]},
         {"id": "b", "kind": "task", "next": []},
         {"id": "c", "kind": "task", "next": []}],                     # human 分支不唯一
        [{"id": "a", "kind": "weird", "next": []}],                    # 非法 kind
    ]
    for bad_nodes in bad_cases:
        try:
            validate_workflow(bad_nodes)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_nodes}")

    # ---------- simulate
    assert simulate(good, {"check": "auto"}) == ["start", "check", "auto", "done"]
    assert simulate(good, {"check": "human"}) == ["start", "check", "human", "done"]
    decisions = {"check": "auto"}
    simulate(good, decisions)
    assert decisions == {"check": "auto"}, "不得修改 decisions"
    try:
        simulate(good, {"check": "nope"})
    except ValueError:
        pass
    else:
        raise AssertionError("非法分支应拒绝")
    try:
        simulate(good, {}, max_steps=2)
    except ValueError:
        pass
    else:
        raise AssertionError("步数超限应拒绝")

    print("验收通过 ✅")
