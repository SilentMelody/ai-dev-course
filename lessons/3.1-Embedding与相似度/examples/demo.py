from math import sqrt


def cosine(left, right):
    if not left or len(left) != len(right):
        raise ValueError("向量维度不一致或为空")
    dot = sum(a * b for a, b in zip(left, right))
    norm = sqrt(sum(a * a for a in left)) * sqrt(sum(b * b for b in right))
    if norm == 0:
        raise ValueError("零向量没有方向")
    return dot / norm


if __name__ == "__main__":
    query = (2, 1, 0)  # 业务词汇的教学特征
    for sentence, vector in [("退票流程", (4, 2, 0)), ("付款方式", (1, 1, 1)), ("办公地址", (0, 0, 2))]:
        print(sentence, round(cosine(query, vector), 3))
