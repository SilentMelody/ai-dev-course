def run(actions, limit, repeat_limit):
    observations = []
    previous = None
    repeats = 0
    for action in actions[:limit]:
        if action == "finish":
            return "complete", observations
        repeats = repeats + 1 if action == previous else 1
        if repeats > repeat_limit:
            return "repeated", observations
        observations.append(f"查询到 {action} 的结果")
        previous = action
    return "limit", observations


if __name__ == "__main__":
    for actions in (["a", "finish"], ["a", "a", "a"], ["a", "b", "c"]):
        print(run(actions, 3, 2))
