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

    raise NotImplementedError("请完成 build_summary_prompt")


def build_intent_prompt(question: str) -> str:
    """TODO 题 2：构造 two-shot 售后分类提示词。

分类只能是：退款、物流、商品、其他。
要求：
    - question 不能是空白字符串，否则抛 ValueError。
    - 包含两个示例：缺少配件 → 商品；物流一周未更新 → 物流。
    - 最后一组必须是当前 question，且以 "分类：" 结束，方便模型续写。
    """
    raise NotImplementedError("请完成 build_intent_prompt")


def build_review_prompt(review: str) -> str:
    """TODO 题 3：构造评论处理提示词。

要求：
    - review 不能是空白字符串，否则抛 ValueError。
    - 写明步骤：提取明确事实 → 判断是否需要人工跟进 → 输出结果。
    - 人工跟进规则：包含“退款”“投诉”或“破损”时为“需要”，否则为“不需要”。
    - 用 <review> 与 </review> 包住 review。
    - 输出严格两行：结论：<需要/不需要>，依据：<原文事实>。
    """

    raise NotImplementedError("请完成 build_review_prompt")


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
