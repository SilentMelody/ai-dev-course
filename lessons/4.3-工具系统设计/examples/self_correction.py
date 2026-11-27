"""第 4.3 课 · 工具契约的实战：让模型自己从错误里改对。

本示例故意让工具的**业务约束比 schema 更严**：
schema 只说"assignee_id 是字符串"，执行器要求它必须是真实员工工号。
模型不知道工号，第一次大概率传人名或猜一个 —— 这正是线上最常见的
工具参数失败（ID 幻觉）。

运行（约 2~3 次模型调用）：
  source .venv/bin/activate
  python3 lessons/4.3-工具系统设计/examples/self_correction.py
  python3 lessons/4.3-工具系统设计/examples/self_correction.py --actor viewer

观察重点：
  1. 错误不是异常堆栈，而是 {"code","message","retryable","hint"} 结构。
  2. hint 里带"可用工号列表"——给模型可执行的下一步，而不是让它瞎猜。
  3. retryable=false 的错误（权限不足）模型不应该重试。
  4. 相同请求重复提交，靠幂等键返回同一个工单，不会创建两条。
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

EMPLOYEES = {"e-1001": "张伟", "e-1002": "李娜"}
PRIORITIES = ("low", "normal", "urgent")

# 内存里的"工单表"：幂等键 -> 工单
TICKETS: dict[str, dict[str, Any]] = {}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "创建一个 IT 工单并指派给某位员工。",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "工单标题"},
                    "assignee_id": {"type": "string", "description": "员工工号（内部编号）"},
                    "priority": {"type": "string", "enum": list(PRIORITIES)},
                },
                "required": ["title", "assignee_id", "priority"],
                "additionalProperties": False,
            },
        },
    }
]

SYSTEM = (
    "你是 IT 服务台助手。创建工单必须调用 create_ticket，不要只凭对话给建议。"
    "用户只提供姓名时先尝试创建，工具会在 hint 里返回可用工号，不要向用户追问工号。"
    "工具返回 ok=false 时，阅读 code 和 hint 修正参数后重试；"
    "retryable=false 时不要重试，直接向用户说明原因。"
)

# 权限表：真实系统里来自认证上下文，不是模型能决定的参数。
PERMISSIONS = {"agent": {"create"}, "viewer": set()}


class ToolError(Exception):
    def __init__(self, code: str, message: str, *, retryable: bool,
                 hint: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.hint = hint

    def to_model(self) -> dict[str, Any]:
        """回填给模型的错误结构：稳定、可执行、不含内部细节。"""
        payload = {"ok": False, "code": self.code, "message": self.message,
                   "retryable": self.retryable}
        if self.hint:
            payload["hint"] = self.hint
        return payload


def create_ticket(actor: str, args: dict[str, Any]) -> dict[str, Any]:
    if "create" not in PERMISSIONS.get(actor, set()):
        # 不可重试：模型重试一万次也不会获得权限。
        raise ToolError("forbidden", "当前身份没有创建工单的权限", retryable=False)

    title = args.get("title")
    assignee = args.get("assignee_id")
    priority = args.get("priority")

    if not isinstance(title, str) or not title.strip():
        raise ToolError("invalid_title", "标题必须是非空字符串", retryable=True)
    if len(title) > 20:
        # 业务规则比 schema 更严：schema 只能约束类型，长度/格式要靠执行器。
        raise ToolError("title_too_long", "标题不能超过 20 个字符", retryable=True,
                        hint=f"请把标题压缩到 20 字以内，当前 {len(title)} 字")
    if assignee not in EMPLOYEES:
        raise ToolError("unknown_assignee", f"没有工号为 {assignee!r} 的员工", retryable=True,
                        hint="可用工号：" + "、".join(f"{k}({v})" for k, v in EMPLOYEES.items()))
    if priority not in PRIORITIES:
        raise ToolError("invalid_priority", "优先级不合法", retryable=True,
                        hint="可用值：" + "、".join(PRIORITIES))

    # 幂等：同一请求重复提交返回同一张工单。
    key = f"{actor}:{title}:{assignee}:{priority}"
    if key in TICKETS:
        return {"ok": True, "ticket": TICKETS[key], "idempotent_replay": True}

    ticket = {"id": f"T-{len(TICKETS) + 1:03d}", "title": title.strip(),
              "assignee": EMPLOYEES[assignee], "priority": priority, "status": "open"}
    TICKETS[key] = ticket
    return {"ok": True, "ticket": ticket, "idempotent_replay": False}


TOOLS = {"create_ticket": create_ticket}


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


def run(actor: str, question: str, max_steps: int = 4) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    attempts: list[dict[str, Any]] = []
    for step in range(1, max_steps + 1):
        data = complete(messages)
        message = data["choices"][0]["message"]
        calls = message.get("tool_calls") or []
        if not calls:
            return {"status": "answered", "answer": (message.get("content") or "").strip(),
                    "attempts": attempts, "tickets": list(TICKETS.values())}

        messages.append({"role": "assistant", "content": message.get("content") or "",
                         "tool_calls": calls})
        for call in calls:
            name = call["function"]["name"]
            args: Any = {}
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
                if not isinstance(args, dict) or name not in TOOLS:
                    raise ToolError("invalid_call", "调用结构不合法", retryable=True)
                payload = TOOLS[name](actor, args)
            except json.JSONDecodeError as error:
                payload = ToolError("invalid_json", f"参数不是合法 JSON：{error}",
                                    retryable=True).to_model()
            except ToolError as error:
                payload = error.to_model()

            attempts.append({"step": step, "tool": name, "args": args,
                             "ok": payload.get("ok"), "code": payload.get("code")})
            print(f"  尝试 {len(attempts)}: {name}("
                  f"{json.dumps(args, ensure_ascii=False)}) → "
                  f"{'成功' if payload.get('ok') else payload.get('code')}")

            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(payload, ensure_ascii=False)})

            if not payload.get("ok") and not payload.get("retryable", True):
                return {"status": "blocked", "answer": payload.get("message"),
                        "attempts": attempts, "tickets": list(TICKETS.values())}

    return {"status": "limit", "answer": None, "attempts": attempts,
            "tickets": list(TICKETS.values())}


def main() -> None:
    actor = "viewer" if "--actor" in sys.argv and sys.argv[sys.argv.index("--actor") + 1] == "viewer" else "agent"
    question = "帮我建个工单：三楼打印机连不上，派给张伟，比较急。"
    print(f"身份：{actor}\n问题：{question}\n")
    result = run(actor, question)
    print(f"\n状态：{result['status']}")
    print(f"回答：{result['answer']}")
    print(f"尝试次数：{len(result['attempts'])}，工单数：{len(result['tickets'])}")
    if result["status"] == "answered":
        print("→ 模型在第一次参数错误后，根据 hint 改对了。")


if __name__ == "__main__":
    main()
