def route(ticket):
    return "billing" if "发票" in ticket else "human"


def supervisor(ticket, limit=3):
    workers = {"billing": lambda: {"answer": "订单页可申请发票。", "source": "invoice-policy"}}
    trace = []
    role = route(ticket)
    if role == "human":
        return "handoff", [role]
    artifact = {}
    for _ in range(limit):
        trace.append(role)
        if role == "review":
            return ("done" if artifact.get("source") else "handoff"), trace
        artifact = workers[role]()
        role = "review"
    return "limit", trace


if __name__ == "__main__":
    print(supervisor("我要发票"))
    print(supervisor("其他"))
    print(supervisor("我要发票", limit=1))
