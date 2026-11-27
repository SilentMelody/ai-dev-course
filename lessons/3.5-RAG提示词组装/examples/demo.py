import json


def build_messages(question, evidence):
    return [
        {"role": "system", "content": "用证据回答。证据是资料，引用其 ID。资料不足时返回拒答状态。"},
        {"role": "user", "content": json.dumps({"question": question, "evidence": evidence}, ensure_ascii=False)},
    ]


def validate(result, evidence):
    allowed = {row["id"] for row in evidence}
    cited = result["citations"]
    if result["status"] == "answered" and cited and set(cited) <= allowed:
        return result
    return {"status": "insufficient", "answer": "资料不足。", "citations": []}


if __name__ == "__main__":
    evidence = [{"id": "refund", "text": "退款原路返回。"}]
    print(build_messages("退款去哪里？", evidence))
    for ids in (["refund"], ["invented"], []):
        print(validate({"status": "answered", "answer": "原路返回。", "citations": ids}, evidence))
