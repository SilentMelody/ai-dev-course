"""1.4 编程练习：构造可检查的提示词模板。

运行：
  python3 lessons/1.4-提示工程基础/exercise/prompt_templates.py

这个练习不调用真实模型，只检查提示词是否包含必要结构。
"""

from __future__ import annotations


def build_summary_prompt(article: str, max_bullets: int) -> str:
    """TODO 题 1：构造摘要提示词。

要求：
    - article 不能是空白字符串，max_bullets 必须在 1 到 5 之间，否则抛 ValueError。
    - 写清任务、输出条数、保留数字、不要猜测。
    - 用 <article> 与 </article> 包住 article。
    - 要求每条以 "- " 开头。
    """

    if not isinstance(article, str) or not article.strip():
        raise ValueError("article 不能是空白字符串")
    if not isinstance(max_bullets, int) or max_bullets < 1 or max_bullets > 5:
        raise ValueError("max_bullets 必须是在 1 到 5 之间的整数")
    return f"""
    任务：将 article 中的内容摘要提取，保留明确信息，资料不足时不要猜测
    输入：<article>{article}</article>
    输出：{max_bullets}条，每条以 "- " 开头，每条中间换行符，结尾不换行
    """


def build_intent_prompt(question: str) -> str:
    """TODO 题 2：构造 two-shot 售后分类提示词。

分类只能是：退款、物流、商品、其他。
要求：
    - question 不能是空白字符串，否则抛 ValueError。
    - 包含两个示例：缺少配件 → 商品；物流一周未更新 → 物流。
    - 最后一组必须是当前 question，且以 "分类：" 结束，方便模型续写。
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question 不能为空")
    return f"""
    任务：将 question 中的内容分类，参考示例，分类只能是：退款、物流、商品、其他这四种的其中一种，不要自己创造分类
    示例1：
    输入：缺少配件
    输出：分类：商品
    示例2：
    输入：物流一周未更新
    输出：分类：物流
    当前问题：
    输入：<question>{question}</question>
    输出：分类：
    """ 


def build_review_prompt(review: str) -> str:
    """TODO 题 3：构造评论处理提示词。

要求：
    - review 不能是空白字符串，否则抛 ValueError。
    - 写明步骤：提取明确事实 → 判断是否需要人工跟进 → 输出结果。
    - 人工跟进规则：包含“退款”“投诉”或“破损”时为“需要”，否则为“不需要”。
    - 用 <review> 与 </review> 包住 review。
    - 输出严格两行：结论：<需要/不需要>，依据：<原文事实>。
    """

    if not isinstance(review, str) or not review.strip():
        raise ValueError("review 不能是空白字符串")
    return f"""
    任务：将 review 中的内容提取明确事实，判断是否需要人工跟进，并按照格式输出结果。
    规则：原文中包含“退款”“投诉”或“破损”等关键词时为“需要”，否则为“不需要”
    输出：输出严格两行：结论：<需要/不需要>，依据：<原文事实>
    示例1：
    输入：收到的杯子已经破损，我想申请退款。
    输出：
    ```
    结论：需要
    依据：破损
    ```
    示例2：
    输入：杯子很好看。
    输出：
    ```
    结论：不需要
    依据：没有提到退款、投诉或破损等关键词
    ```
    输入：<review>{review}</review>
    输出：
    """


def main() -> None:
    summary_prompt = build_summary_prompt(
        "订单 A102 已退款 199 元，预计 3 个工作日到账。用户询问发票重开流程。",
        2,
    )
    intent_prompt = build_intent_prompt("包裹一直没有更新，什么时候能到？")
    review_prompt = build_review_prompt("收到的杯子已经破损，我想申请退款。")

    print("=== 摘要提示词 ===")
    print(summary_prompt)
    print("\n=== 分类提示词 ===")
    print(intent_prompt)
    print("\n=== 评论处理提示词 ===")
    print(review_prompt)

    assert "<article>" in summary_prompt and "</article>" in summary_prompt
    assert "分类：" in intent_prompt
    assert "结论：<需要/不需要>" in review_prompt
    print("\n验收通过：三个提示词都包含必要结构。")


if __name__ == "__main__":
    main()
