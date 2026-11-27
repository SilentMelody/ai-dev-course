from typing import NotRequired, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class State(TypedDict):
    draft: str
    status: NotRequired[str]


def review(state):
    decision = interrupt({"draft": state["draft"], "choices": ["approve", "reject"]})
    return {"status": "approved" if decision == "approve" else "rejected"}


if __name__ == "__main__":
    graph = StateGraph(State)
    graph.add_node("review", review)
    graph.add_edge(START, "review")
    graph.add_edge("review", END)
    app = graph.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "review-1"}}
    paused = app.invoke({"draft": "图书馆周报"}, config)
    assert paused["__interrupt__"]
    print(paused["__interrupt__"][0].value)
    resumed = app.invoke(Command(resume="approve"), config)
    assert resumed["status"] == "approved"
    print(resumed["status"])
