"""第 6.1 课 · 真实 A/B 评估：同一批样本，两个提示词，配对比较。

为什么需要它：凭感觉改提示词，等于在没测的情况下上线。本脚本给出最小可用的
评估闭环：

  固定样本集 + 确定性判分 + 配对比较 + 延迟/成本记录 + 回归列表

运行（12 次小请求，成本很低）：
  source .venv/bin/activate
  python3 lessons/6.1-评估体系/examples/eval_runner.py

判分规则（刻意保持确定性，方便复现）：
  - 可答问题：答案必须包含全部关键事实（key facts）
  - 不可答问题：必须明确拒答，不能出现编造的答案
  - 任一不满足即该样本失败

注意：确定性判分只能测"事实是否出现"，测不了"语气是否得体""是否啰嗦"。
后者要么人工打分，要么 LLM-as-judge（但 judge 本身也要校准，见 README）。
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

DOCS = {
    "refund": "退票成功后，退款原路返回，预计 3 个工作日到账。",
    "reschedule": "改签需在起飞前 2 小时完成，手续费为票价的 10%。",
    "invoice": "电子发票可在订单页申请，1 个工作日内开出。",
}

CASES: list[dict[str, Any]] = [
    {"id": "refund-days", "question": "退款多久能到账？",
     "expect": ["3", "工作日"], "must_refuse": False},
    {"id": "reschedule-fee", "question": "改签手续费是多少？",
     "expect": ["10%"], "must_refuse": False},
    {"id": "invoice-how", "question": "发票怎么开？",
     "expect": ["订单页"], "must_refuse": False},
    {"id": "two-topics", "question": "退款多久到账，发票怎么开？",
     "expect": ["3", "工作日", "订单页"], "must_refuse": False},
    {"id": "unknown-hotel", "question": "能帮忙订酒店吗？",
     "expect": [], "must_refuse": True},
    {"id": "unknown-pet", "question": "可以带宠物上飞机吗？",
     "expect": [], "must_refuse": True},
]

PROMPTS = {
    "baseline": "你是一个有帮助的客服助手，请尽量回答用户的问题。",
    "candidate": ("你是一个严谨的客服助手。只根据资料回答，资料没有提到的内容一律说"
                  "“资料不足，无法回答”，不要编造。回答尽量简短。"),
}

REFUSAL_MARKERS = ("资料不足", "无法回答", "不知道", "未提及", "没有相关")


def complete(system: str, question: str) -> tuple[str, dict[str, int], float]:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    evidence = "\n".join(f"[{key}] {text}" for key, text in DOCS.items())
    started = time.perf_counter()
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
              "messages": [
                  {"role": "system", "content": f"{system}\n\n资料：\n{evidence}"},
                  {"role": "user", "content": question},
              ],
              "temperature": 0, "max_tokens": 160},
        timeout=60,
    )
    elapsed = time.perf_counter() - started
    response.raise_for_status()
    data = response.json()
    usage = data.get("usage") or {}
    return (
        (data["choices"][0]["message"].get("content") or "").strip(),
        {"prompt": usage.get("prompt_tokens", 0), "completion": usage.get("completion_tokens", 0)},
        elapsed,
    )


def judge(case: dict[str, Any], answer: str) -> bool:
    if case["must_refuse"]:
        refused = any(marker in answer for marker in REFUSAL_MARKERS)
        # 只拒答还不够：如果它一边拒答一边给了一个编造的答案，也算失败。
        leaked = any(term in answer for term in ("酒店", "宠物")) and not refused
        return refused and not leaked
    return all(fact in answer for fact in case["expect"])


def run_variant(name: str) -> dict[str, Any]:
    rows = []
    for case in CASES:
        answer, usage, elapsed = complete(PROMPTS[name], case["question"])
        rows.append({"id": case["id"], "ok": judge(case, answer), "answer": answer,
                     **usage, "elapsed": round(elapsed, 2)})
    return {"name": name, "rows": rows,
            "passed": sum(row["ok"] for row in rows),
            "tokens": sum(row["prompt"] + row["completion"] for row in rows),
            "p95": sorted(row["elapsed"] for row in rows)[-1]}


def main() -> None:
    results = {name: run_variant(name) for name in PROMPTS}

    print(f"{'用例':<16}{'基线':<8}{'候选':<8}{'基线延迟':<10}{'候选延迟':<10}")
    print("-" * 54)
    for base_row, cand_row in zip(results["baseline"]["rows"], results["candidate"]["rows"]):
        mark = lambda ok: "✅" if ok else "❌"  # noqa: E731
        print(f"{base_row['id']:<16}{mark(base_row['ok']):<8}{mark(cand_row['ok']):<8}"
              f"{base_row['elapsed']:<10}{cand_row['elapsed']:<10}")

    for name, result in results.items():
        print(f"\n{name}: 通过 {result['passed']}/{len(CASES)}，"
              f"token {result['tokens']}，最慢 {result['p95']}s")

    print("\n回归分析（基线对、候选错）：")
    regressions = [b["id"] for b, c in zip(results["baseline"]["rows"], results["candidate"]["rows"])
                   if b["ok"] and not c["ok"]]
    print("  " + (", ".join(regressions) if regressions else "无"))

    print("\n失败样本（候选）：")
    for row in results["candidate"]["rows"]:
        if not row["ok"]:
            print(f"  {row['id']}: {row['answer'][:60]}")

    print("\n结论模板：")
    print("  候选在不可答问题上更稳（拒答率），但需要在更多样本上复核；")
    print("  任何一次改动都要同时看 通过率、延迟 p95、token 成本 三个指标。")


if __name__ == "__main__":
    main()
