def process(payload):
    if payload.get("has_receipt") is True:
        return {"status": "ready"}
    return {"status": "need_details"}


if __name__ == "__main__":
    for payload in ({"has_receipt": True}, {"has_receipt": False}, {}):
        print(payload, process(payload))
