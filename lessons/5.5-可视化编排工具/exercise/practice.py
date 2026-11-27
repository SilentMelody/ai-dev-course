"""第 5.5 课练习：把内部工作流导出到低代码平台。

低代码平台（n8n / Dify / Coze）的 JSON 格式各不相同，但表达的是同一张图。
真正的工作不是"会用鼠标拖"，而是：
  1. 有一份平台无关的内部定义
  2. 能导出成目标平台的格式（而不是被平台锁死）
  3. 导出前能校验（悬空引用、多入口、环）

完成三个 TODO 后运行：
  python3 lessons/5.5-可视化编排工具/exercise/practice.py
"""

from __future__ import annotations

import copy


# ------------------------------------------------------------------ TODO 1
def validate_flow(flow: dict) -> None:
    """校验平台无关的工作流定义，非法则 ValueError。

    flow 形如：
      {"name": str, "steps": [{"id": str, "type": str, "params": dict, "next": [str]}]}

    规则：
    - name 非空；steps 非空列表。
    - id 非空且唯一；type 非空；params 是字典（缺省为 {}）；next 是字符串列表。
    - next 中的 id 必须存在。
    - 恰好一个入口（没有前驱的步骤）。
    - 不允许环。
    """
    raise NotImplementedError("请完成 validate_flow")


# ------------------------------------------------------------------ TODO 2
def to_n8n(flow: dict) -> dict:
    """导出为 n8n 风格：nodes + connections。

    结构：
      {"name": flow["name"],
       "nodes": [{"name": id, "type": type, "parameters": params,
                  "position": [index * 200, 0]}],
       "connections": {id: {"main": [[{"node": nxt, "type": "main", "index": 0}]]}}}

    要求：
    - 先调用 validate_flow。
    - nodes 保持 steps 的定义顺序。
    - 没有后继的步骤不出现在 connections 里。
    - 不修改 flow。
    """
    raise NotImplementedError("请完成 to_n8n")


# ------------------------------------------------------------------ TODO 3
def to_dify(flow: dict) -> dict:
    """导出为 Dify 风格：graph.nodes + graph.edges。

    结构：
      {"app": {"name": flow["name"]},
       "graph": {"nodes": [{"id": id, "data": {"type": type, "params": params}}],
                 "edges": [{"source": src, "target": dst}, ...]}}

    要求：
    - 先调用 validate_flow。
    - edges 的顺序 = steps 定义顺序 × next 列表顺序。
    - 不修改 flow。
    """
    raise NotImplementedError("请完成 to_dify")


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    flow = {
        "name": "工单自动处理",
        "steps": [
            {"id": "intake", "type": "webhook", "params": {"path": "/ticket"}, "next": ["classify"]},
            {"id": "classify", "type": "llm", "params": {"prompt": "分类"}, "next": ["reply", "human"]},
            {"id": "reply", "type": "http", "params": {"url": "https://example.com"}, "next": []},
            {"id": "human", "type": "approval", "params": {}, "next": []},
        ],
    }
    validate_flow(flow)

    n8n = to_n8n(flow)
    assert n8n["name"] == "工单自动处理"
    assert [node["name"] for node in n8n["nodes"]] == ["intake", "classify", "reply", "human"]
    assert n8n["nodes"][1]["position"] == [200, 0]
    assert n8n["connections"]["intake"]["main"][0][0]["node"] == "classify"
    assert len(n8n["connections"]["classify"]["main"][0]) == 2
    assert "reply" not in n8n["connections"], "无后继不写连接"

    dify = to_dify(flow)
    assert dify["app"]["name"] == "工单自动处理"
    assert [node["id"] for node in dify["graph"]["nodes"]] == ["intake", "classify", "reply", "human"]
    assert dify["graph"]["edges"] == [
        {"source": "intake", "target": "classify"},
        {"source": "classify", "target": "reply"},
        {"source": "classify", "target": "human"},
    ]

    # 不可变性
    snapshot = copy.deepcopy(flow)
    to_n8n(flow)
    to_dify(flow)
    assert flow == snapshot

    # 非法定义
    bad_flows = [
        {**flow, "name": ""},
        {**flow, "steps": []},
        {**flow, "steps": flow["steps"] + [{"id": "intake", "type": "x", "next": []}]},
        {**flow, "steps": [{"id": "a", "type": "x", "next": ["nope"]}]},
        {**flow, "steps": [{"id": "a", "type": "x", "next": []},
                           {"id": "b", "type": "x", "next": []}]},
        {**flow, "steps": [{"id": "a", "type": "x", "next": ["b"]},
                           {"id": "b", "type": "x", "next": ["a"]}]},
        {**flow, "steps": [{"id": "a", "type": "", "next": []}]},
        {**flow, "steps": [{"id": "a", "type": "x", "params": [], "next": []}]},
    ]
    for bad in bad_flows:
        try:
            validate_flow(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    print("验收通过 ✅")
