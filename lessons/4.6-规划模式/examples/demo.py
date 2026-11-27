def run(tasks):
    outputs = {}
    while len(outputs) < len(tasks):
        ready = [name for name, (deps, _) in tasks.items() if name not in outputs and all(d in outputs for d in deps)]
        if not ready:
            raise ValueError("存在环或缺少依赖")
        print("就绪", ready)
        for name in ready:
            deps, action = tasks[name]
            outputs[name] = action(*(outputs[key] for key in deps))
    return outputs


if __name__ == "__main__":
    tasks = {"week1": ([], lambda: 12), "week2": ([], lambda: 15),
             "delta": (["week1", "week2"], lambda a, b: b - a),
             "report": (["delta"], lambda delta: f"增加 {delta} 册 [week1, week2]")}
    print(run(tasks)["report"])
