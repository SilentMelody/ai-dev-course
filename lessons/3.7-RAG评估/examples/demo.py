def metrics(cases, k):
    hit = recall = reciprocal_rank = 0.0
    answerable = [case for case in cases if case["gold"]]
    for case in answerable:
        ranked = list(dict.fromkeys(case["ranked"]))[:k]
        relevant = set(ranked) & case["gold"]
        hit += bool(relevant)
        recall += len(relevant) / len(case["gold"])
        reciprocal_rank += next((1 / i for i, key in enumerate(ranked, 1) if key in relevant), 0)
    count = len(answerable)
    return {"hit": hit / count, "recall": recall / count, "mrr": reciprocal_rank / count} if count else {}


if __name__ == "__main__":
    cases = [
        {"gold": {"terms", "refund"}, "ranked": ["receipt", "refund", "terms"]},
        {"gold": {"receipt"}, "ranked": ["receipt"]},
        {"gold": set(), "ranked": ["terms"]},
    ]
    for k in (1, 2, 3):
        print(k, metrics(cases, k))
