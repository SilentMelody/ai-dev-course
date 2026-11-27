INVENTORY = {"notebook": 30}
PRICES = {"notebook": 5}


def dispatch(actor, name, args, drafts):
    if not isinstance(args, dict):
        return {"ok": False, "error": "rejected"}
    sku = args.get("sku")
    if name == "stock" and set(args) == {"sku"} and isinstance(sku, str) and sku in INVENTORY:
        return {"ok": True, "units": INVENTORY[args["sku"]]}
    if name == "total" and set(args) == {"sku", "quantity"}:
        quantity = args["quantity"]
        if isinstance(sku, str) and sku in PRICES and type(quantity) is int and 1 <= quantity <= 30:
            return {"ok": True, "amount": quantity * PRICES[args["sku"]]}
    if name == "draft" and actor == "editor" and set(args) == {"key", "text"}:
        key, text = args["key"], args["text"]
        if isinstance(key, str) and key and isinstance(text, str) and 0 < len(text) <= 80:
            saved = drafts.setdefault((actor, key), text)
            return {"ok": True, "key": key} if saved == text else {"ok": False, "error": "conflict"}
    return {"ok": False, "error": "rejected"}


if __name__ == "__main__":
    drafts = {}
    print(dispatch("viewer", "stock", {"sku": "notebook"}, drafts))
    print(dispatch("viewer", "total", {"sku": "notebook", "quantity": 4}, drafts))
    for actor in ("viewer", "editor", "editor"):
        print(dispatch(actor, "draft", {"key": "draft-1", "text": "采购四本笔记本"}, drafts))
    assert len(drafts) == 1
