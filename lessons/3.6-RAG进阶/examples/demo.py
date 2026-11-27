def rrf(rankings, offset=60):
    scores = {}
    for ranking in rankings:
        for rank, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] = scores.get(key, 0) + 1 / (offset + rank)
    return sorted(scores, key=lambda key: (-scores[key], key))


if __name__ == "__main__":
    lexical = ["policy-old", "policy-current", "receipt"]
    semantic = ["guide", "policy-current", "policy-old"]
    fused = rrf([lexical, semantic])
    # 模拟重排器从候选正文识别当前版本时的评分
    relevance = {"policy-old": 0.2, "policy-current": 0.95, "receipt": 0.1, "guide": 0.4}
    reranked = sorted(fused[:3], key=relevance.get, reverse=True)
    for name, ranking in [("lexical", lexical), ("hybrid", fused), ("rerank", reranked)]:
        reciprocal_rank = 1 / (ranking.index("policy-current") + 1)
        print(name, ranking, "RR=", reciprocal_rank)
