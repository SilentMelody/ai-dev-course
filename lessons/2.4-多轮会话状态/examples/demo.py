from copy import deepcopy


def recent_turns(turns, budget):
    selected = []
    for turn in reversed(turns):
        if turn["tokens"] > budget:
            break
        selected.append(turn)
        budget -= turn["tokens"]
    return deepcopy(list(reversed(selected)))


if __name__ == "__main__":
    sessions = {("u1", "chat"): [
        {"tokens": 12, "messages": ["旧问题", "旧回复"]},
        {"tokens": 8, "messages": ["user", "assistant.tool_calls", "tool", "assistant"]},
    ]}
    history = sessions[("u1", "chat")]
    for allowance in (7, 8, 20):
        print(allowance, recent_turns(history, allowance))
    assert not sessions.get(("u2", "chat"))
