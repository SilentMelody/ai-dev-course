"""第 5.4 课 · 多 Agent：一个真实模型做 supervisor 的路由。

结构：
  supervisor（模型）  — 看状态，决定下一个谁来干、或结束
  researcher（确定性）— 检索本地文档，产出 facts + sources
  writer（模型）      — 只根据 facts 写答复，不允许引入外部知识

三个设计要点：
  1. supervisor 的输出是**结构化决策**（JSON），不是自由文本，方便校验与重放。
  2. 节点之间传的是**契约对象**（facts / sources / draft），不是聊天记录。
  3. 完成条件由代码检查，不能由模型说了算：没有来源、没有草稿，不许 finish。

运行（约 2~4 次模型调用）：
  source .venv/bin/activate
  python3 lessons/5.4-多Agent模式/examples/supervisor.py
  python3 lessons/5.4-多Agent模式/examples/supervisor.py "退款多久到账？可以开发票吗？"
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

DOCS = {
    "refund": "退票成功后，退款原路返回，预计 3 个工作日到账。",
    "reschedule": "改签需在起飞前 2 小时完成，手续费为票价的 10%。",
    "invoice": "电子发票可在订单页申请，1 个工作日内开出。",
}

TOOLS = ("researcher", "writer", "finish")


def complete(messages: list[dict[str, Any]], *, json_mode: bool = False,
             max_tokens: int = 500) -> dict[str, Any]:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    body: dict[str, Any] = {
        "model": os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    response = httpx.post(f"{base_url}/chat/completions",
                          headers={"Authorization": f"Bearer {api_key}"},
                          json=body, timeout=60)
    response.raise_for_status()
    return response.json()


# ------------------------------------------------------------------ 状态与节点
def empty_state(question: str) -> dict[str, Any]:
    return {"question": question, "facts": [], "sources": [], "draft": None, "notes": []}


def researcher(state: dict[str, Any]) -> dict[str, Any]:
    """确定性节点：不需要模型的地方就别用模型（5.1 的原则）。

    真实项目里这里可能是向量检索；本课用关键词，够用且可复现。
    """
    question = state["question"]
    # 中文没有空格，用字符二元组做轻量匹配：不引入分词依赖，也足够演示。
    query_grams = {question[i:i + 2] for i in range(len(question) - 1)}
    hits = []
    for doc_id, text in DOCS.items():
        doc_grams = {text[i:i + 2] for i in range(len(text) - 1)}
        score = len(query_grams & doc_grams)
        if score >= 1:  # 至少一个二元组重合；排序会把弱相关的放后面
            hits.append((doc_id, text, score))
    hits.sort(key=lambda item: (-item[2], item[0]))
    state["facts"] = [{"id": doc_id, "text": text} for doc_id, text, _ in hits]
    state["sources"] = [doc_id for doc_id, _, _ in hits]
    state["notes"].append(f"researcher 命中 {len(hits)} 条")
    return state


WRITER_SYSTEM = (
    "你是答复撰写员。只能使用给定的 facts 写作，不得引入 facts 之外的知识。"
    "每个结论后面用 [来源ID] 标注，例如 [refund]。facts 为空时只回复“资料不足”。"
)


def writer(state: dict[str, Any]) -> dict[str, Any]:
    facts = state["facts"]
    if not facts:
        state["draft"] = "资料不足，无法回答。"
        state["notes"].append("writer 无 facts，输出资料不足")
        return state
    payload = "\n".join(f"[{row['id']}] {row['text']}" for row in facts)
    data = complete([
        {"role": "system", "content": WRITER_SYSTEM},
        {"role": "user", "content": f"问题：{state['question']}\n\nfacts：\n{payload}"},
    ], max_tokens=400)
    state["draft"] = (data["choices"][0]["message"].get("content") or "").strip()
    state["notes"].append(f"writer 写出 {len(state['draft'])} 字")
    return state


# ------------------------------------------------------------------ supervisor
SUPERVISOR_SYSTEM = (
    "你是多 Agent 的调度者。看当前状态决定下一步，只输出 JSON："
    '{"next": "researcher"|"writer"|"finish", "reason": "一句话原因"}。'
    "规则：没有检索结果就必须先 researcher；没有草稿就不能 finish；"
    "草稿存在且有来源时，finish。"
)


def supervise(state: dict[str, Any]) -> dict[str, Any]:
    status = {
        "question": state["question"],
        "facts": len(state["facts"]),
        "sources": state["sources"],
        "draft": (state["draft"] or "")[:120],
        "steps": state["notes"],
    }
    data = complete([
        {"role": "system", "content": SUPERVISOR_SYSTEM},
        {"role": "user", "content": json.dumps(status, ensure_ascii=False)},
    ], json_mode=True, max_tokens=150)
    raw = data["choices"][0]["message"].get("content") or "{}"
    try:
        decision = json.loads(raw)
    except json.JSONDecodeError:
        decision = {"next": "finish", "reason": "supervisor 返回非法 JSON"}
    return validate_decision(decision, state)


def validate_decision(decision: Any, state: dict[str, Any]) -> dict[str, Any]:
    """模型的决定同样不可信：未知动作、提前结束都要被拦住。"""
    if not isinstance(decision, dict) or decision.get("next") not in TOOLS:
        return {"next": "finish", "reason": "非法决策，降级结束", "invalid": True}
    nxt = decision["next"]
    if nxt == "finish":
        if not state["draft"]:
            return {"next": "writer", "reason": "没有草稿，不能结束", "forced": True}
        if not state["sources"]:
            return {"next": "researcher", "reason": "没有来源，不能结束", "forced": True}
        if not any(f"[{sid}]" in state["draft"] for sid in state["sources"]):
            return {"next": "writer", "reason": "草稿缺少引用标注", "forced": True}
    return {"next": nxt, "reason": str(decision.get("reason", ""))[:80]}


# ------------------------------------------------------------------ 主循环
def run(question: str, max_rounds: int = 5) -> dict[str, Any]:
    state = empty_state(question)
    history: list[dict[str, Any]] = []
    last_next = None

    for round_no in range(1, max_rounds + 1):
        decision = supervise(state)
        # 防止同一个动作连续两次：说明 supervisor 没在推进。
        if decision["next"] == last_next and decision["next"] != "finish":
            decision = {"next": "finish", "reason": "重复调度，提前结束", "forced": True}
        last_next = decision["next"]
        history.append({"round": round_no, **decision})
        print(f"  第 {round_no} 轮 → {decision['next']}（{decision['reason']}）")

        if decision["next"] == "finish":
            ok = bool(state["draft"]) and bool(state["sources"])
            return {"status": "answered" if ok else "blocked", "draft": state["draft"],
                    "sources": state["sources"], "history": history, "state": state}
        state = (researcher if decision["next"] == "researcher" else writer)(state)

    return {"status": "limit", "draft": state["draft"], "sources": state["sources"],
            "history": history, "state": state}


def main() -> None:
    question = " ".join(sys.argv[1:]) or "改签要收多少手续费？能开发票吗？"
    print(f"问题：{question}\n")
    result = run(question)
    print(f"\n状态：{result['status']}")
    print(f"来源：{result['sources']}")
    print(f"答复：{result['draft']}")
    print("\n交接记录：")
    for row in result["history"]:
        print(f"  round {row['round']}: {row['next']}  {row['reason']}")


if __name__ == "__main__":
    main()
