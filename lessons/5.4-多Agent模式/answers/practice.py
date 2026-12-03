"""第 5.4 课练习：多 Agent 的交接契约与完成条件。

不调用真实 API。多 Agent 出错，十次有九次不是"模型不够聪明"，而是：

  1. 交接物没有 schema —— 下游拿到一堆自由文本，无法判断缺什么
  2. 完成条件交给模型 —— 它说"好了"，其实草稿是空的
  3. 合并时覆盖了证据 —— 后一个节点把前一个的 sources 冲掉

三个 任务 分别对应这三条。

完成后运行：
  python3 lessons/5.4-多Agent模式/answers/practice.py
"""

from __future__ import annotations

import copy
from typing import Any

AGENTS = ("researcher", "writer", "reviewer")
STATUSES = ("ok", "blocked")


# ------------------------------------------------------------------ 任务 1
def build_handoff(from_agent: str, to_agent: str, artifact: Any,
                  status: str = "ok") -> dict[str, Any]:
    """构造一条交接记录，任何不合规都抛 ValueError。

    规则：
    - from_agent 必须在 AGENTS 中；to_agent 必须在 AGENTS 中且不能等于 from_agent。
    - status 必须在 STATUSES 中。
    - artifact 必须是非空字典。
    - status == "ok" 时，artifact 里必须有非空的 "sources"（list[str]，去重后非空）。
    - 返回新字典 {"from","to","artifact","status"}，其中 artifact 深拷贝，
      并把 sources 去重（保持首次出现顺序）。
    - 不修改传入的 artifact。
    """
    if from_agent not in AGENTS or to_agent not in AGENTS or from_agent == to_agent:
        raise ValueError("交接参与方无效")
    if status not in STATUSES or not isinstance(artifact, dict) or not artifact:
        raise ValueError("交接状态或内容无效")
    result = copy.deepcopy(artifact)
    sources = result.get("sources")
    if "sources" in result:
        if not isinstance(sources, list) or any(not isinstance(src, str) or not src.strip() for src in sources):
            raise ValueError("sources 必须是非空字符串列表")
        result["sources"] = list(dict.fromkeys(sources))
    if status == "ok" and not sources:
        raise ValueError("成功交接必须包含来源")
    return {"from": from_agent, "to": to_agent, "artifact": result, "status": status}


# ------------------------------------------------------------------ 任务 2
def apply_handoff(state: dict[str, Any], handoff: dict[str, Any]) -> dict[str, Any]:
    """把交接产物合并进状态，返回新状态，不修改 state / handoff。

    合并规则：
    - sources：与已有 sources 合并去重，**保持首次出现顺序**（旧的在前）。
    - facts：artifact["facts"] 是 list[dict]，按 "id" 去重后追加（已存在同 id 的保留旧值）。
    - draft：artifact 有 "draft" 且是非空字符串时覆盖；否则保留原值。
    - history：追加一条 {"from","to","status"}（只这三个字段），旧的在前面。
    - 其余字段原样保留（deepcopy）。
    """
    result = copy.deepcopy(state)
    artifact = copy.deepcopy(handoff["artifact"])
    result["sources"] = list(dict.fromkeys([*result.get("sources", []), *artifact.get("sources", [])]))
    facts = result.setdefault("facts", [])
    seen = {fact["id"] for fact in facts}
    for fact in artifact.get("facts", []):
        if fact["id"] not in seen:
            facts.append(fact)
            seen.add(fact["id"])
    draft = artifact.get("draft")
    if isinstance(draft, str) and draft.strip():
        result["draft"] = draft
    result.setdefault("history", []).append({field: handoff[field] for field in ("from", "to", "status")})
    return result


# ------------------------------------------------------------------ 任务 3
def finalize(state: dict[str, Any]) -> dict[str, Any]:
    """按完成条件给出最终结果，返回新字典。

    返回 {"status", "answer", "sources", "reason"}：
    - 全部满足时 status="answered"，answer=draft。
    - 不满足时 status="blocked"，answer=None，reason 说明第一个不满足的条件。
    - 检查顺序（命中即返回）：
        1. 没有 draft 或 draft 去空白后为空 → "missing_draft"
        2. 没有 sources → "missing_sources"
        3. draft 里没有出现任何一个 "[来源ID]" 形式的引用 → "missing_citation"
    - 有引用时，引用必须**覆盖全部** sources，否则 "incomplete_citation"。
      （ID 取自 sources，格式为 [id]，例如 [refund]。）
    - 不修改 state。
    """
    draft, sources = state.get("draft"), list(state.get("sources") or [])
    result = {"status": "blocked", "answer": None, "sources": sources, "reason": None}
    if not isinstance(draft, str) or not draft.strip():
        result["reason"] = "missing_draft"
    elif not sources:
        result["reason"] = "missing_sources"
    else:
        cited = [source for source in sources if f"[{source}]" in draft]
        if not cited:
            result["reason"] = "missing_citation"
        elif len(cited) < len(sources):
            result["reason"] = "incomplete_citation"
        else:
            result.update(status="answered", answer=draft)
    return result


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- build_handoff：校验
    handoff = build_handoff("researcher", "writer",
                            {"facts": [{"id": "refund", "text": "退款原路返回"}],
                             "sources": ["refund", "refund", "invoice"]})
    assert handoff["artifact"]["sources"] == ["refund", "invoice"]
    assert handoff["from"] == "researcher" and handoff["to"] == "writer"
    assert handoff["status"] == "ok"

    source = {"facts": [], "sources": ["a"]}
    built = build_handoff("researcher", "writer", source)
    built["artifact"]["sources"].append("b")
    assert source["sources"] == ["a"], "不得修改输入"

    for bad in (
        ("nobody", "writer", {"sources": ["a"]}),
        ("researcher", "researcher", {"sources": ["a"]}),
        ("researcher", "writer", {"sources": ["a"]}, "weird"),
        ("researcher", "writer", {}),
        ("researcher", "writer", {"sources": []}),
        ("researcher", "writer", {"sources": "refund"}),
        ("researcher", "writer", {"sources": [1]}),
    ):
        try:
            build_handoff(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # blocked 不要求 sources
    blocked = build_handoff("researcher", "writer", {"note": "查不到"}, status="blocked")
    assert blocked["status"] == "blocked"

    # ---------- apply_handoff：合并
    state = {"question": "退款多久到账？", "facts": [{"id": "refund", "text": "原路返回"}],
             "sources": ["refund"], "draft": None, "history": []}
    merged = apply_handoff(state, build_handoff(
        "researcher", "writer",
        {"facts": [{"id": "refund", "text": "覆盖文本"}, {"id": "invoice", "text": "可开发票"}],
         "sources": ["invoice", "refund"]}))
    assert merged["sources"] == ["refund", "invoice"], merged["sources"]
    assert [row["id"] for row in merged["facts"]] == ["refund", "invoice"]
    assert merged["facts"][0]["text"] == "原路返回", "同 id 保留旧值"
    assert merged["history"][-1] == {"from": "researcher", "to": "writer", "status": "ok"}
    assert state["sources"] == ["refund"] and state["draft"] is None, "不得修改原 state"

    draft_text = "退款 3 个工作日 [refund]，发票 1 个工作日 [invoice]"
    with_draft = apply_handoff(merged, build_handoff(
        "writer", "reviewer", {"sources": ["refund"], "draft": draft_text}))
    assert with_draft["draft"] == draft_text

    # ---------- finalize：完成条件（state 里的 sources 都必须被引用）
    assert finalize(with_draft)["status"] == "answered"
    assert finalize(with_draft)["answer"] == draft_text

    cases = [
        ({"draft": None, "sources": ["refund"]}, "missing_draft"),
        ({"draft": "   ", "sources": ["refund"]}, "missing_draft"),
        ({"draft": "答案 [refund]", "sources": []}, "missing_sources"),
        ({"draft": "答案", "sources": ["refund"]}, "missing_citation"),
        ({"draft": "答案 [refund]", "sources": ["refund", "invoice"]}, "incomplete_citation"),
    ]
    for patch, reason in cases:
        state_case = {"question": "q", "facts": [], "sources": ["refund"], "draft": None, "history": []}
        state_case.update(patch)
        result = finalize(state_case)
        assert result["status"] == "blocked", (patch, result)
        assert result["answer"] is None
        assert result["reason"] == reason, (patch, result["reason"])

    # 多个来源都引用到才算完整
    complete = {"question": "q", "facts": [], "sources": ["refund", "invoice"],
                "draft": "退款 3 天 [refund]，发票 1 天 [invoice]", "history": []}
    assert finalize(complete)["status"] == "answered"

    print("验收通过 ✅")
