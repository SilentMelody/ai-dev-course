"""0.3 题 3（选做）：用 OpenAI 兼容 SDK 对比两个模型。"""


import os

from dotenv import load_dotenv
from openai import OpenAI


def compare_models(question: str) -> None:
    load_dotenv()
    models = (
        os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash"),
        os.getenv("DEEPSEEK_REASONING_MODEL", "deepseek-reasoner"),
    )
    with OpenAI(
        api_key=os.environ["DEEPSEEK_API_KEY"],
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    ) as client:
        for model in models:
            text, reasoning = [], []
            with client.chat.completions.create(
                model=model, messages=[{"role": "user", "content": question}], stream=True
            ) as stream:
                for chunk in stream:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    text.append(delta.content or "")
                    reasoning.append(getattr(delta, "reasoning_content", None) or "")
            print(f"{model}: {''.join(text)}")
            print(f"reasoning_content 字符数：{len(''.join(reasoning))}")


if __name__ == "__main__":
    compare_models("请计算：17 × 23 等于多少？")
