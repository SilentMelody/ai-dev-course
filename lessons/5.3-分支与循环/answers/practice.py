"""第 5.3 课练习：人工审批的状态与恢复。

审批流程最容易出错的不是 UI，而是三件事：
  1. 审批绑定的版本对不上（用户批的是旧稿）
  2. 恢复时重复执行写操作（发了两遍）
  3. 状态机允许非法操作（已发布的还能再批）

完成三个 任务 后运行：
  python3 lessons/5.3-分支与循环/answers/practice.py
"""

from __future__ import annotations

import copy

DECISIONS = ("approve", "reject", "edit")
ACTIONS = {
    "draft": ("approve", "reject", "edit"),
    "approved": ("publish",),
    "rejected": ("edit",),
    "published": (),
}


def validate_draft(draft: dict) -> None:
    if (not isinstance(draft, dict) or not isinstance(draft.get("id"), str)
        or not draft["id"].strip() or type(draft.get("version")) is not int or draft["version"] < 1
        or not isinstance(draft.get("status"), str) or draft["status"] not in ACTIONS
        or not isinstance(draft.get("content"), str) or "review" not in draft
        or not isinstance(draft["review"], (dict, type(None)))):
        raise ValueError("稿件格式无效")


# ------------------------------------------------------------------ 任务 1
def review(draft: dict, decision: str, actor: str, new_content: str | None = None) -> dict:
    """处理一次审核，返回新 draft（深拷贝），不修改输入。

    draft 形如：
      {"id": str, "version": int >= 1, "status": "draft"|"approved"|"rejected"|"published",
       "content": str, "review": dict | None}

    规则：
    - draft 结构非法 / decision 不在 DECISIONS / actor 为空 → ValueError。
    - 只有 status == "draft" 的稿子能被审核；否则 ValueError。
    - approve：status="approved"，review={"actor","decision"}。
    - reject ：status="rejected"，review={"actor","decision"}。
    - edit   ：必须提供非空 new_content；内容更新；version + 1；
               status 回到 "draft"；review 记录 {"actor","decision"}。
    - version 必须原样保留在返回结果里（edit 除外）。
    """
    validate_draft(draft)
    if decision not in DECISIONS or not isinstance(actor, str) or not actor.strip() or draft["status"] != "draft":
        raise ValueError("无效审核操作")
    result = copy.deepcopy(draft)
    result["review"] = {"actor": actor, "decision": decision}
    if decision == "edit":
        if not isinstance(new_content, str) or not new_content.strip():
            raise ValueError("编辑时必须提供新正文")
        result.update(content=new_content, version=draft["version"] + 1)
    else:
        result["status"] = "approved" if decision == "approve" else "rejected"
    return result


# ------------------------------------------------------------------ 任务 2
def publish(draft: dict, approval: dict) -> dict:
    """按审批结果发布，返回新 draft（深拷贝）。

    approval 形如 {"version": int, "decision": str, "actor": str}。

    规则：
    - draft 已 published：直接返回 {"published": True, "replayed": True, ...}，
      **不再执行发布**（幂等）。
    - approval.version 必须等于 draft.version，否则 ValueError("stale_approval")。
    - approval.decision 必须是 "approve"，否则 ValueError。
    - draft.status 必须是 "approved"，否则 ValueError。
    - 成功：status="published"，返回结果里带 published=True、replayed=False。
    """
    validate_draft(draft)
    result = copy.deepcopy(draft)
    if draft["status"] == "published":
        return {**result, "published": True, "replayed": True}
    if not isinstance(approval, dict) or type(approval.get("version")) is not int:
        raise ValueError("审批格式无效")
    if approval["version"] != draft["version"]:
        raise ValueError("stale_approval")
    if (approval.get("decision") != "approve" or draft["status"] != "approved"
        or not isinstance(approval.get("actor"), str) or not approval["actor"].strip()):
        raise ValueError("需要有效批准才能发布")
    return {**result, "status": "published", "published": True, "replayed": False}


# ------------------------------------------------------------------ 任务 3
def next_actions(draft: dict) -> list[str]:
    """给前端用的"当前可执行动作"列表，按固定顺序。

    规则：
    - status == "draft"   → ["approve", "reject", "edit"]
    - status == "approved" → ["publish"]
    - status == "rejected" → ["edit"]
    - status == "published" → []
    - 未知状态 → ValueError
    """
    status = draft.get("status")
    if not isinstance(status, str) or status not in ACTIONS:
        raise ValueError("未知稿件状态")
    return list(ACTIONS[status])


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    base = {"id": "d1", "version": 1, "status": "draft", "content": "初稿", "review": None}

    approved = review(base, "approve", "alice")
    assert approved["status"] == "approved"
    assert approved["review"] == {"actor": "alice", "decision": "approve"}
    assert approved["version"] == 1
    assert base["status"] == "draft", "不得修改输入"

    edited = review(base, "edit", "bob", new_content="二稿")
    assert edited["content"] == "二稿" and edited["version"] == 2
    assert edited["status"] == "draft"
    assert review(edited, "edit", "bob", new_content="三稿")["version"] == 3

    for bad in (("approve", ""), ("nope", "bob")):
        try:
            review(base, *bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")
    try:
        review(base, "edit", "bob", new_content="   ")
    except ValueError:
        pass
    else:
        raise AssertionError("空内容应拒绝")
    try:
        review(approved, "approve", "alice")
    except ValueError:
        pass
    else:
        raise AssertionError("已批准的稿子不能再审")

    # ---------- publish
    result = publish(approved, {"version": 1, "decision": "approve", "actor": "alice"})
    assert result["status"] == "published"
    assert result["published"] is True and result["replayed"] is False

    replay = publish(result, {"version": 1, "decision": "approve", "actor": "alice"})
    assert replay["replayed"] is True and replay["status"] == "published"

    for bad_approval, message in (
        ({"version": 0, "decision": "approve", "actor": "a"}, "stale_approval"),
        ({"version": 1, "decision": "reject", "actor": "a"}, None),
    ):
        try:
            publish(approved, bad_approval)
        except ValueError as error:
            if message:
                assert message in str(error), str(error)
        else:
            raise AssertionError(f"应当拒绝：{bad_approval}")
    try:
        publish(base, {"version": 1, "decision": "approve", "actor": "a"})
    except ValueError:
        pass
    else:
        raise AssertionError("未批准的稿子不能发布")

    # ---------- next_actions
    assert next_actions(base) == ["approve", "reject", "edit"]
    assert next_actions(approved) == ["publish"]
    assert next_actions({**base, "status": "rejected"}) == ["edit"]
    assert next_actions(result) == []
    try:
        next_actions({**base, "status": "weird"})
    except ValueError:
        pass
    else:
        raise AssertionError("未知状态应拒绝")

    print("验收通过 ✅")
