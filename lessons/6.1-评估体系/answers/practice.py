"""第 6.1 课练习：评估体系的三件事。

  1. 配对比较：基线 vs 候选，逐样本看修复和回归（不是只看总分）
  2. 分类别统计：总体通过率可能掩盖某个类别的崩塌
  3. LLM-as-judge 校准：judge 和人工的一致性，用 kappa 量化

完成三个 任务 后运行：
  python3 lessons/6.1-评估体系/answers/practice.py
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any


# ------------------------------------------------------------------ 任务 1
def paired_compare(baseline: dict[str, bool], candidate: dict[str, bool]) -> dict[str, Any]:
    """逐样本比较两个版本。

    返回 {"fixed": [...], "regressed": [...], "unchanged": int,
          "baseline_pass": int, "candidate_pass": int, "n": int}。

    规则：
    - 只在 baseline 里的样本：候选视为失败。
    - 只在 candidate 里的样本：忽略。
    - fixed：基线失败、候选通过（按 baseline 键顺序）。
    - regressed：基线通过、候选失败（按 baseline 键顺序）。
    - unchanged：两边结果相同的样本数。
    - baseline_pass / candidate_pass 只统计 baseline 的样本。
    """
    fixed, regressed = [], []
    baseline_pass = candidate_pass = unchanged = 0
    for sample, before in baseline.items():
        after = candidate.get(sample, False)
        baseline_pass += before
        candidate_pass += after
        if before == after:
            unchanged += 1
        elif after:
            fixed.append(sample)
        else:
            regressed.append(sample)
    return {
        "fixed": fixed, "regressed": regressed, "unchanged": unchanged,
        "baseline_pass": baseline_pass, "candidate_pass": candidate_pass, "n": len(baseline),
    }


# ------------------------------------------------------------------ 任务 2
def by_category(cases: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """按类别统计。

    每条 case：{"id": str, "category": str, "passed": bool}
    返回 {category: {"n": int, "pass_rate": float}}，pass_rate 保留 4 位小数。
    要求：
    - cases 为空 → ValueError。
    - 字段缺失/类型错 → ValueError。
    - 结果按类别名字典序返回（方便对比输出）。
    """
    if not isinstance(cases, list) or not cases:
        raise ValueError("至少需要一个评估样本")
    counts = defaultdict(lambda: [0, 0])
    for case in cases:
        if (not isinstance(case, dict) or not isinstance(case.get("id"), str) or not case["id"].strip()
            or not isinstance(case.get("category"), str) or not case["category"].strip()
            or type(case.get("passed")) is not bool):
            raise ValueError("样本字段无效")
        total = counts[case["category"]]
        total[0] += 1
        total[1] += case["passed"]
    return {
        category: {"n": n, "pass_rate": round(passed / n, 4)}
        for category, (n, passed) in sorted(counts.items())
    }


# ------------------------------------------------------------------ 任务 3
def judge_agreement(human: dict[str, bool], judge: dict[str, bool]) -> dict[str, float]:
    """计算人工评分与 LLM judge 的一致率与 Cohen's kappa。

    返回 {"n","agreement","kappa"}：
    - 只统计两边都有的样本；n == 0 → ValueError。
    - agreement = 一致数 / n，保留 4 位。
    - kappa = (po - pe) / (1 - pe)：
        po = agreement
        pe = Σ P(人工=类别) * P(judge=类别)，类别取 True/False
      pe == 1 时（两边都恒定且相同）返回 kappa=1.0。
    - 保留 4 位小数。
    """
    pairs = [(value, judge[key]) for key, value in human.items() if key in judge]
    n = len(pairs)
    if not n:
        raise ValueError("没有共同评分的样本")
    agreed = sum(one == two for one, two in pairs)
    human_pass = sum(one for one, _ in pairs)
    judge_pass = sum(two for _, two in pairs)
    chance = human_pass * judge_pass + (n - human_pass) * (n - judge_pass)
    denominator = n * n - chance
    kappa = (agreed * n - chance) / denominator if denominator else 1.0
    return {"n": n, "agreement": round(agreed / n, 4), "kappa": round(kappa, 4)}


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- paired_compare
    baseline = {"a": True, "b": False, "c": True, "d": True}
    candidate = {"a": True, "b": True, "c": False}
    result = paired_compare(baseline, candidate)
    assert result["fixed"] == ["b"]
    assert result["regressed"] == ["c", "d"]
    assert result["unchanged"] == 1
    assert result["baseline_pass"] == 3 and result["candidate_pass"] == 2
    assert result["n"] == 4
    assert paired_compare({}, {"x": True})["n"] == 0

    # ---------- by_category
    cases = [
        {"id": "1", "category": "退款", "passed": True},
        {"id": "2", "category": "退款", "passed": False},
        {"id": "3", "category": "发票", "passed": True},
    ]
    stats = by_category(cases)
    assert list(stats) == ["发票", "退款"], "按类别名排序"
    assert stats["退款"] == {"n": 2, "pass_rate": 0.5}
    assert stats["发票"] == {"n": 1, "pass_rate": 1.0}

    for bad_cases in ([], [{"id": "1"}], [{"id": "1", "category": "", "passed": True}],
                      [{"id": "1", "category": "x", "passed": 1}]):
        try:
            by_category(bad_cases)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_cases}")

    # ---------- judge_agreement
    human = {"a": True, "b": True, "c": False, "d": False}
    judge = {"a": True, "b": False, "c": False, "d": True}
    # 一致：a、c → po=0.5；人工 P(T)=0.5，judge P(T)=0.5 → pe=0.5 → kappa=0
    agreement = judge_agreement(human, judge)
    assert agreement["n"] == 4
    assert agreement["agreement"] == 0.5
    assert agreement["kappa"] == 0.0

    perfect = judge_agreement({"a": True, "b": False}, {"a": True, "b": False})
    assert perfect["agreement"] == 1.0 and perfect["kappa"] == 1.0

    # 只有一边样本 → 不参与
    partial = judge_agreement({"a": True, "z": True}, {"a": True})
    assert partial["n"] == 1 and partial["agreement"] == 1.0

    try:
        judge_agreement({"a": True}, {"b": True})
    except ValueError:
        pass
    else:
        raise AssertionError("没有共同样本应拒绝")

    print("验收通过 ✅")
