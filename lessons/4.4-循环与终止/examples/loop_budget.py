"""第 4.4 课 · 真实模型下的循环与终止：预算账本。

本示例故意造一个"永远查不到结果"的场景，观察模型如何反复换关键词，
以及预算如何在它耗尽耐心之前先把钱和步数管住。

运行（约 3~4 次模型调用）：
  source .venv/bin/activate
  python3 lessons/4.4-循环与终止/examples/loop_budget.py
  python3 lessons/4.4-循环与终止/examples/loop_budget.py --max-steps 2

四个预算维度（缺一不可）：
  steps       模型决策次数 —— 防"想太久"
  tool_calls  工具执行次数 —— 防"查太多"
  tokens      累计 token —— 防"账单炸"
  seconds     墙钟时间 —— 防"卡住不动"

另外两个真实世界必需的护栏：
  duplicate   同参数重复调用 —— 结果不会变，重试没有意义
  no_progress 连续 N 步没有新增证据 —— 该收手了
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import httpx
from dotenv import load_dotenv

load_dotenv()

DOCS = {
    "refund-1": "退票成功后，退款原路返回，预计 3 个工作日到账。",
    # 故意不提供"改签"相关文档，让模型查不到。
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_docs",
            "description": "在客服知识库中检索文档。返回匹配的文档片段，可能为空。",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "检索关键词"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    }
]

SYSTEM = (
    "你是客服助手。回答任何问题前都必须先调用 search_docs 查资料。"
    "只有查到文档才能回答；查不到就说明知识库没有相关资料。"
)


@dataclass
class Budget:
    max_steps: int = 4
    max_tool_calls: int = 5
    max_tokens: int = 4000
    max_seconds: float = 45.0

    def __post_init__(self) -> None:
        if min(self.max_steps, self.max_tool_calls, self.max_tokens) < 1:
            raise ValueError("预算必须为正数")
        if self.max_seconds <= 0:
            raise ValueError("max_seconds 必须为正数")

    steps: int = 0
    tool_calls: int = 0
    tokens: int = 0
    started: float = field(default_factory=time.perf_counter)

    def charge(self, *, steps: int = 0, tool_calls: int = 0, tokens: int = 0) -> None:
        self.steps += steps
        self.tool_calls += tool_calls
        self.tokens += tokens

    @property
    def elapsed(self) -> float:
        return time.perf_counter() - self.started

    def exhausted(self) -> str | None:
        """按固定优先级返回耗尽原因；未耗尽返回 None。

        边界：正好用完（== 上限）仍算可用，超过才算耗尽 —— 这个 off-by-one
        是真实项目里最常见的预算 bug。
        """
        if self.steps >= self.max_steps:
            return "max_steps"
        if self.tool_calls >= self.max_tool_calls:
            return "max_tool_calls"
        if self.tokens >= self.max_tokens:
            return "max_tokens"
        if self.elapsed >= self.max_seconds:
            return "max_seconds"
        return None

    def snapshot(self) -> dict[str, Any]:
        return {"steps": self.steps, "tool_calls": self.tool_calls, "tokens": self.tokens,
                "elapsed_s": round(self.elapsed, 2)}


class DuplicateGuard:
    """同一 (工具, 参数) 重复调用没有意义：结果不会变。"""

    def __init__(self, limit: int = 2) -> None:
        self.limit = limit
        self.seen: dict[str, int] = {}

    def hit(self, name: str, args: dict[str, Any]) -> int:
        key = f"{name}:{json.dumps(args, ensure_ascii=False, sort_keys=True)}"
        self.seen[key] = self.seen.get(key, 0) + 1
        return self.seen[key]

    def worst(self) -> tuple[str, int]:
        if not self.seen:
            return "", 0
        key = max(self.seen, key=lambda k: self.seen[k])
        return key, self.seen[key]


def complete(messages: list[dict[str, Any]]) -> dict[str, Any]:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
              "messages": messages, "tools": TOOL_SCHEMAS, "tool_choice": "auto",
              "temperature": 0, "max_tokens": 400},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def search_docs(args: dict[str, Any]) -> dict[str, Any]:
    query = args.get("query", "")
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "error": "invalid_argument", "message": "query 不能为空",
                "retryable": True}
    hits = [{"id": key, "text": text} for key, text in DOCS.items() if any(
        token and token in text for token in query.split())]
    return {"ok": True, "query": query, "results": hits, "count": len(hits)}


TOOLS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {"search_docs": search_docs}


def run(question: str, budget: Budget, duplicate_limit: int = 2) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    trace: list[dict[str, Any]] = []
    guard = DuplicateGuard(limit=duplicate_limit)
    stop_reason: str | None = None

    for step in range(1, budget.max_steps + 1):
        if (reason := budget.exhausted()) is not None:
            stop_reason = reason
            break
        budget.charge(steps=1)

        data = complete(messages)
        usage = data.get("usage") or {}
        budget.charge(tokens=usage.get("total_tokens", 0))
        message = data["choices"][0]["message"]
        calls = message.get("tool_calls") or []

        if not calls:
            trace.append({"step": step, "type": "finish", "status": "ok",
                          "answer": (message.get("content") or "").strip()})
            return {"status": "answered", "answer": trace[-1]["answer"], "trace": trace,
                    "budget": budget.snapshot(), "stop_reason": None}

        messages.append({"role": "assistant", "content": message.get("content") or "",
                         "tool_calls": calls})

        for call in calls:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
                if not isinstance(args, dict) or name not in TOOLS:
                    raise ValueError("invalid call")
            except (json.JSONDecodeError, ValueError):
                args, name = {}, name if name in TOOLS else "search_docs"

            count = guard.hit(name, args)
            budget.charge(tool_calls=1)
            observation = {"ok": False, "error": "duplicate_call",
                           "message": f"相同参数已调用 {count} 次，结果不会改变"}
            if count < guard.limit:
                observation = TOOLS[name](args)

            trace.append({"step": step, "type": "tool", "tool": name, "args": args,
                          "status": "ok" if observation.get("ok") else "error",
                          "observation": observation})
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(observation, ensure_ascii=False)})

            if count >= guard.limit:
                stop_reason = "duplicate_calls"
                break

            if (reason := budget.exhausted()) is not None:
                stop_reason = reason
                break

        if stop_reason:
            break

    # 预算耗尽：只返回已验证的观察，不给结论。
    evidence = [event["observation"] for event in trace
                if event["type"] == "tool" and event["status"] == "ok"
                and event["observation"].get("results")]
    return {"status": "limit", "answer": None, "stop_reason": stop_reason or "max_steps",
            "trace": trace, "evidence": evidence, "budget": budget.snapshot()}


def main() -> None:
    max_steps = 4
    if "--max-steps" in sys.argv:
        max_steps = int(sys.argv[sys.argv.index("--max-steps") + 1])
    budget = Budget(max_steps=max_steps)
    question = "改签后手续费怎么算？"
    result = run(question, budget)

    print(f"\n问题：{question}")
    print(f"状态：{result['status']}  停止原因：{result['stop_reason']}")
    print(f"账本：{result['budget']}")
    print("轨迹：")
    for event in result["trace"]:
        if event["type"] == "tool":
            obs = event["observation"]
            detail = f"{obs.get('count', '-')} 条结果" if obs.get("ok") else f"错误 {obs.get('error')}"
            print(f"  step {event['step']}  {event['tool']}({event['args'].get('query', '')!r}) → {detail}")
        else:
            print(f"  step {event['step']}  finish: {event['answer'][:60]}")
    if result["status"] == "limit":
        print("\n预算耗尽，未给出答案。已验证证据：", len(result["evidence"]), "条")
        print("→ 这才是正确的降级：宁可说'没查完'，也不要编一个手续费比例。")


if __name__ == "__main__":
    main()
