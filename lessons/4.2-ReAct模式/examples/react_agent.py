"""第 4.2 课 · 真实 ReAct：由模型自己决定下一步（原生 tool calling 版）。

和 examples/demo.py 的分工：
  demo.py        用固定脚本产生轨迹，练习"事件长什么样"（离线、可复现）
  本文件          把决策交给真实模型，练习"模型不听话时怎么办"（在线、要花钱）

两者不是替代关系：先用 demo.py 把轨迹结构定下来，再用本文件看真实模型
怎么在同样的轨迹里走出不同的路。

运行（每次约 2~4 次模型调用）：
  source .venv/bin/activate
  python3 lessons/4.2-ReAct模式/examples/react_agent.py
  python3 lessons/4.2-ReAct模式/examples/react_agent.py "第三周比第一周多多少？"
  python3 lessons/4.2-ReAct模式/examples/react_agent.py --show-reasoning "第一周和第二周相差多少？"

观察重点：
  1. 模型会并行发出两个查询（一次 assistant 消息里两条 tool_call）。
  2. 工具返回错误时，模型下一步会怎么处理 —— 它会换参数、换工具，还是直接编答案。
  3. reasoning_content（内部推理）和 trace（可审计事件）是两种东西，别混进同一个字段。
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any, Callable

import httpx
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------- 工具定义
# 工具 = 给模型看的 schema + 给自己执行的真实函数。两者必须一一对应，
# 否则模型能"调用"一个不存在的工具，或传进你根本没校验的参数。

RECORDS = {"week1": 12, "week2": 15}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "week_records",
            "description": "查询某一周的图书借阅量。只支持 week1、week2。",
            "parameters": {
                "type": "object",
                "properties": {"week": {"type": "string", "enum": ["week1", "week2"]}},
                "required": ["week"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "difference",
            "description": "计算两个整数的差（a - b）。",
            "parameters": {
                "type": "object",
                "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        },
    },
]


class ToolError(Exception):
    """工具的执行错误。带上稳定错误码和是否可重试，方便把错误回填给模型。"""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def tool_week_records(args: dict[str, Any]) -> dict[str, Any]:
    week = args.get("week")
    if week not in RECORDS:
        # 注意：schema 已经用 enum 限定了取值，但模型仍可能传 week3。
        # 校验要以服务端为准，schema 只是"提示"，不是"保证"。
        raise ToolError("unknown_week", f"没有 {week} 的数据，可用值：week1、week2", retryable=False)
    return {"week": week, "borrowed": RECORDS[week]}


def tool_difference(args: dict[str, Any]) -> dict[str, Any]:
    a, b = args.get("a"), args.get("b")
    if type(a) is not int or type(b) is not int:  # 用 type() 而不是 isinstance：bool 也是 int
        raise ToolError("invalid_argument", "a 和 b 必须是整数", retryable=True)
    return {"a": a, "b": b, "difference": a - b}


TOOLS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "week_records": tool_week_records,
    "difference": tool_difference,
}


# ---------------------------------------------------------------- 模型调用


def complete(messages: list[dict[str, Any]]) -> dict[str, Any]:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "tool_choice": "auto",
            "temperature": 0,
            "max_tokens": 600,
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


# ---------------------------------------------------------------- 循环本体

SYSTEM = (
    "你是一个会使用工具的助手。需要事实时先调用工具，不要凭记忆回答。"
    "工具报错时阅读错误码，修正参数后重试；无法获得数据就说明资料不足。"
    "最后用一句中文回答，并说明数字来自哪次查询。"
)


def run(question: str, max_steps: int = 6, show_reasoning: bool = False) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    trace: list[dict[str, Any]] = []
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    started = time.perf_counter()

    for step in range(1, max_steps + 1):
        data = complete(messages)
        message = data["choices"][0]["message"]
        turn_usage = data.get("usage") or {}
        usage["prompt_tokens"] += turn_usage.get("prompt_tokens", 0)
        usage["completion_tokens"] += turn_usage.get("completion_tokens", 0)

        reasoning = (message.get("reasoning_content") or "").strip()
        if reasoning and show_reasoning:
            print(f"\n[第 {step} 步] 内部推理（不是答案，别直接给用户看）：")
            print(f"  {reasoning[:300]}{'…' if len(reasoning) > 300 else ''}")

        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            answer = (message.get("content") or "").strip()
            trace.append({"step": step, "type": "finish", "status": "ok", "answer": answer})
            return {"status": "answered" if answer else "empty", "answer": answer, "trace": trace,
                    "usage": usage, "elapsed_s": round(time.perf_counter() - started, 2)}

        # 先把 assistant 的这条消息原样放回历史：tool_calls 的 id 必须能被后续 tool 消息对上。
        messages.append({"role": "assistant", "content": message.get("content") or "",
                         "tool_calls": tool_calls})

        for call in tool_calls:
            name = call["function"]["name"]
            raw_args = call["function"].get("arguments") or "{}"
            call_id = call["id"]
            args: Any = {}
            try:
                args = json.loads(raw_args)
                if not isinstance(args, dict):
                    raise ToolError("invalid_arguments", "arguments 必须是 JSON 对象")
                if name not in TOOLS:
                    raise ToolError("unknown_tool", f"没有工具 {name}")
                result = TOOLS[name](args)
                status, payload = "ok", {"ok": True, "result": result}
            except ToolError as error:
                status = "error"
                payload = {"ok": False, "error": error.code, "message": error.message,
                           "retryable": error.retryable}
            except json.JSONDecodeError as error:
                args = {"_raw": raw_args[:120]}
                status, payload = "error", {"ok": False, "error": "invalid_json",
                                            "message": str(error), "retryable": True}

            trace.append({"step": step, "type": "tool", "tool": name, "args": args,
                          "status": status, "observation": payload})
            print(f"\n[第 {step} 步] 调用 {name}({json.dumps(args, ensure_ascii=False)})")
            print(f"  结果：{json.dumps(payload, ensure_ascii=False)[:200]}")

            messages.append({"role": "tool", "tool_call_id": call_id,
                             "content": json.dumps(payload, ensure_ascii=False)})

    # 预算耗尽：返回可解释的状态，而不是编一个答案。
    trace.append({"step": max_steps + 1, "type": "limit", "status": "limit",
                  "answer": "达到最大步数，未得到结论"})
    return {"status": "limit", "answer": "达到最大步数，未得到结论", "trace": trace,
            "usage": usage, "elapsed_s": round(time.perf_counter() - started, 2)}


def main() -> None:
    argv = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    question = argv[0] if argv else "第一周和第二周的图书借阅量分别是多少？相差多少？"
    result = run(question, show_reasoning="--show-reasoning" in sys.argv)

    print("\n" + "=" * 60)
    print("问题：", question)
    print("状态：", result["status"])
    print("回答：", result["answer"])
    print("步数：", len({event["step"] for event in result["trace"]}))
    print("用量：", result["usage"], f"耗时 {result['elapsed_s']}s")
    print("轨迹：")
    for event in result["trace"]:
        if event["type"] == "tool":
            print(f"  step {event['step']} [{event['status']}] {event['tool']} "
                  f"{json.dumps(event['args'], ensure_ascii=False)}")
        else:
            print(f"  step {event['step']} [{event['type']}] {event.get('answer', '')}")


if __name__ == "__main__":
    main()
