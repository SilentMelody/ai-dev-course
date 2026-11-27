import json
from pathlib import Path


DOCUMENTS = {
    ("team-a", "finance-v1"): {"term": "退款", "text": "退款原路返回。"},
    ("team-b", "library-v2"): {"term": "借阅", "text": "借阅时限为十四天。"},
}


def handle(tenant, question):
    if "提交" in question:
        return {"status": "needs_review", "answer": "草稿待审核。", "citations": [], "version": 1}
    for (owner, document_id), document in DOCUMENTS.items():
        if owner == tenant and document["term"] in question:
            return {"status": "answered", "answer": document["text"], "citations": [document_id]}
    return {"status": "insufficient", "answer": "知识库没有相关资料。", "citations": []}


def can_resume(draft, approval):
    return (draft["status"] == "needs_review" and approval.get("decision") == "approve"
            and draft["version"] == approval.get("version"))


if __name__ == "__main__":
    cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    matches = 0
    for case in cases:
        result = handle(case["tenant"], case["question"])
        passed = (result["status"], result["citations"]) == (case["expected"], case["citations"])
        matches += passed
        print(case["id"], passed, result)
    print(f"通过 {matches}/{len(cases)}")
    assert matches == len(cases)
    draft = handle("team-a", "请提交采购报销")
    assert not can_resume(draft, {"version": 0, "decision": "approve"})
    assert not can_resume(draft, {"version": 1, "decision": "reject"})
    assert can_resume(draft, {"version": 1, "decision": "approve"})
