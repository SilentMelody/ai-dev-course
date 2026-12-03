"""评估一个售后工单分类器，同一组 20 条带标签用例比较两个规则版本。"""

from pprint import pprint

from practice import by_category, paired_compare

CASES = [
    ("r01", "退款", "订单已取消，怎么申请退款？"),
    ("r02", "退款", "退票后钱什么时候到账？"),
    ("r03", "退款", "能把这笔钱退回支付账户吗？"),
    ("r04", "退款", "退款后还能开票吗？这笔钱几天到账？"),
    ("r05", "退款", "扣了两次，希望退回重复支付的金额"),
    ("r06", "退款", "我要取消购买并退钱"),
    ("l01", "物流", "物流一周没有更新"),
    ("l02", "物流", "快递已经寄出了吗？"),
    ("l03", "物流", "运单号在哪里看？"),
    ("l04", "物流", "包裹显示签收却没有收到"),
    ("l05", "物流", "我的配送地址能改吗？"),
    ("l06", "物流", "物流费用怎么算？"),
    ("i01", "发票", "如何申请发票？"),
    ("i02", "发票", "没有收到电子票据"),
    ("i03", "发票", "请修改开票抬头"),
    ("i04", "发票", "发票税号填错了"),
    ("i05", "发票", "能补开上个月的票据吗？"),
    ("o01", "其他", "怎么修改登录密码？"),
    ("o02", "其他", "这里可以在线预订酒店吗？"),
    ("o03", "其他", "订单颜色能改成蓝色吗？"),
]

BASELINE = {
    "退款": ("退款",),
    "物流": ("物流", "快递"),
    "发票": ("发票",),
}
CANDIDATE = {
    "发票": ("发票", "开票", "票据", "抬头"),
    "退款": ("退款", "退票", "退回", "退钱"),
    "物流": ("物流", "快递", "运单", "包裹", "配送"),
}


def classify(text: str, rules: dict[str, tuple[str, ...]]) -> str:
    for category, terms in rules.items():
        if any(term in text for term in terms):
            return category
    return "其他"


def evaluate(rules: dict[str, tuple[str, ...]]) -> dict[str, bool]:
    return {case_id: classify(text, rules) == expected for case_id, expected, text in CASES}


if __name__ == "__main__":
    baseline, candidate = evaluate(BASELINE), evaluate(CANDIDATE)
    comparison = paired_compare(baseline, candidate)
    assert comparison["n"] == 20 and comparison["regressed"] == ["r04"]
    print("配对比较")
    pprint(comparison, sort_dicts=False)
    print("候选按期望类别的通过率")
    pprint(by_category([
        {"id": case_id, "category": expected, "passed": candidate[case_id]}
        for case_id, expected, _ in CASES
    ]), sort_dicts=False)
