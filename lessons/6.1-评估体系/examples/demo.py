CASES = [
    ("a", "billing", "billing", "billing"),
    ("b", "human", "billing", "human"),
    ("c", "technical", "technical", "human"),
    ("d", "human", "human", "human"),
]


def compare(cases):
    wins, regressions = [], []
    for key, expected, baseline, candidate in cases:
        if baseline != expected and candidate == expected:
            wins.append(key)
        if baseline == expected and candidate != expected:
            regressions.append(key)
    return {"wins": wins, "regressions": regressions}


if __name__ == "__main__":
    for column, name in ((2, "baseline"), (3, "candidate")):
        accuracy = sum(row[column] == row[1] for row in CASES) / len(CASES)
        print(name, accuracy)
    print(compare(CASES))
