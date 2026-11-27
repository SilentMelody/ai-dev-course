"""0.3 题 3（选做）：用 OpenAI 兼容 SDK 对比两个模型。"""


def compare_models(question: str) -> None:
    # TODO 题 3。用两个模型回答同一个问题，比较 delta 中的正文和 reasoning_content。
    # 需要实际调用时，先读取 .env，再用 OpenAI 配置密钥和 base_url。
    raise NotImplementedError("请完成题 3 的 compare_models")


if __name__ == "__main__":
    compare_models("请计算：17 × 23 等于多少？")
