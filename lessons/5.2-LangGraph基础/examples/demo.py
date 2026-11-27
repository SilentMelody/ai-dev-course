def normalize(state):
    return {"ticket": state["ticket"].strip()}


def classify(state):
    return {"category": "billing" if "发票" in state["ticket"] else "manual"}


def reply(state):
    return {"answer": "请在订单页申请发票。" if state["category"] == "billing" else "已转人工。"}


if __name__ == "__main__":
    state = {"ticket": "  如何申请发票？ "}
    for node in (normalize, classify, reply):
        state.update(node(state))
        print(node.__name__, state)
