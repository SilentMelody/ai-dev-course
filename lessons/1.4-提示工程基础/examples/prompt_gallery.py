"""本地示例：展示三个稳定提示词的组成部分。"""

from __future__ import annotations


PROMPTS = {
    "翻译": """任务：将 <source> 与 </source> 中的中文翻译成英文。
约束：保留产品名和金额；不要添加解释。
输出：只输出译文。

<source>
这款耳机今天降价到 199 元。
</source>""",
    "摘要": """任务：总结 <article> 与 </article> 中的售后记录。
约束：输出 3 条；保留明确出现的金额和日期；资料不足时不要猜测。
输出：每条以 "- " 开头，总计不超过 120 字。

<article>
订单 A102 已退款 199 元，预计 3 个工作日到账。用户还询问发票重开流程。
</article>""",
    "分类（two-shot）": """任务：将用户问题分类为：退款、物流、商品、其他。

用户：商品少了一件配件
分类：商品

用户：已经一周没有物流更新
分类：物流

用户：我不想要了，怎么退？
分类：""",
}


def main() -> None:
    for title, prompt in PROMPTS.items():
        print(f"\n=== {title} ===")
        print(prompt)


if __name__ == "__main__":
    main()
