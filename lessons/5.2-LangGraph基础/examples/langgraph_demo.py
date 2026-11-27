from typing import NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph

from demo import classify, normalize, reply


class Ticket(TypedDict):
    ticket: str
    category: NotRequired[str]
    answer: NotRequired[str]


if __name__ == "__main__":
    graph = StateGraph(Ticket)
    for node in (normalize, classify, reply):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "normalize")
    graph.add_edge("normalize", "classify")
    graph.add_edge("classify", "reply")
    graph.add_edge("reply", END)
    app = graph.compile()
    state = app.invoke({"ticket": "  如何申请发票？ "})
    assert state["category"] == "billing" and state["answer"] == "请在订单页申请发票。"
    print(state)
