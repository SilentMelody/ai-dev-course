def decide(observations):
    if not observations:
        return "lookup", "week1"
    return "finish", f"第一周图书借阅量为 {observations[-1]} 册。"


def run(decision, max_steps=3):
    observations = []
    records = {"week1": 12, "week2": 15}
    for _ in range(max_steps):
        action, value = decision(tuple(observations))
        if action == "finish":
            return {"status": "ok", "answer": value, "observations": observations}
        if action == "lookup" and value in records:
            observations.append(records[value])
        else:
            return {"status": "invalid_action", "observations": observations}
    return {"status": "limit", "observations": observations}


if __name__ == "__main__":
    print(run(decide))
    print(run(decide, max_steps=1))
