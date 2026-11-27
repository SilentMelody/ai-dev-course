def classify(ticket):
    return "billing" if "发票" in ticket else "manual"


def workflow(ticket):
    category = classify(ticket)
    return ["classify", category, "reply" if category == "billing" else "handoff"]


def agent(ticket, limit):
    trace = []
    for _ in range(limit):
        if not trace:
            trace.append(classify(ticket))
        else:
            return trace + ["reply" if trace[-1] == "billing" else "handoff"]
    return trace + ["limit"]


if __name__ == "__main__":
    for ticket in ("发票如何申请", "我需要帮助"):
        print(workflow(ticket), agent(ticket, 2), agent(ticket, 1))
