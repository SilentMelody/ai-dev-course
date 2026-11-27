import json


def event(name, data):
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


if __name__ == "__main__":
    print(event("delta", {"text": "你好"}), end="")
    print(event("done", {}), end="")
