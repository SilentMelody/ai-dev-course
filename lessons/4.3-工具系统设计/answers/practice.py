"""第 4.3 课练习：工具契约的三道防线。

不调用真实 API。模型给的工具调用是**不可信输入**，你要在它到达业务代码之前
挡住三类问题：

  1. 越权      —— 身份不允许调这个工具（模型无权决定权限）
  2. 坏参数    —— 类型、必填、取值、业务规则
  3. 重复写    —— 重试/重放不能产生两张工单

完成三个 任务 后运行：
  python3 lessons/4.3-工具系统设计/answers/practice.py
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable

# 工具规格：required 的 value 是类型，enum 是允许取值。
TOOL_SPECS: dict[str, dict[str, Any]] = {
    "create_ticket": {
        "permission": "create",
        "required": {"title": str, "assignee_id": str, "priority": str},
        "enum": {"priority": {"low", "normal", "urgent"}},
    },
    "get_stock": {
        "permission": "read",
        "required": {"sku": str},
        "enum": {},
    },
}

EMPLOYEES = {"e-1001", "e-1002"}


@dataclass
class ToolError(Exception):
    code: str
    message: str
    retryable: bool = False
    hint: str | None = None

    def __str__(self) -> str:  # 方便打印
        return f"{self.code}: {self.message}"


# ------------------------------------------------------------------ 任务 1
def authorize_and_validate(name: str, args: Any, permissions: set[str]) -> dict[str, Any]:
    """校验工具名、权限、参数形状，返回规范化后的参数（新字典）。

    规则（任何不合规都抛 ToolError，code 见括号）：
    - name 不在 TOOL_SPECS 中（"unknown_tool"，retryable=False）。
    - args 不是字典（"invalid_arguments"，retryable=True）。
    - spec["permission"] 不在 permissions 中（"forbidden"，retryable=False）。
    - 参数字段集合必须**恰好等于** required 的键集合（"invalid_arguments"，retryable=True）。
    - 每个值类型必须匹配（str 用 isinstance；int 用 type(v) is int，排除 bool）。
    - 有 enum 的字段，值必须在枚举内（"invalid_enum"，retryable=True）。
    - create_ticket 的业务规则：title 去空白后为空时返回 "invalid_arguments"（原验收口径）；
      超过 20 字返回 "title_too_long"（
      retryable=True，hint 里说明当前长度上限）；assignee_id 必须在 EMPLOYEES 中
      （"unknown_assignee"，retryable=True，hint 里列出可用工号）。
    - 返回的参数字典要把字符串首尾空白去掉（只对 str 字段）。
    - 不修改传入的 args。

    注意：权限检查必须在参数检查**之前**——不要向无权限的调用者泄露参数规则。
    """
    if not isinstance(name, str) or name not in TOOL_SPECS:
        raise ToolError("unknown_tool", "工具不存在")
    spec = TOOL_SPECS[name]
    if spec["permission"] not in permissions:
        raise ToolError("forbidden", "无权使用工具")
    if not isinstance(args, dict) or args.keys() != spec["required"].keys():
        raise ToolError("invalid_arguments", "参数字段不匹配", True)
    clean = {}
    for field, expected in spec["required"].items():
        value = args[field]
        valid = type(value) is int if expected is int else isinstance(value, expected)
        if not valid:
            raise ToolError("invalid_arguments", f"{field} 的类型错误", True)
        value = value.strip() if isinstance(value, str) else value
        if field in spec["enum"] and value not in spec["enum"][field]:
            raise ToolError("invalid_enum", f"{field} 不在允许的值中", True)
        clean[field] = value
    if name == "create_ticket":
        if not clean["title"]:
            raise ToolError("invalid_arguments", "标题不能为空", True)
        if len(clean["title"]) > 20:
            raise ToolError("title_too_long", "标题长度不符合要求", True, "标题须有 1 到 20 个字符")
        if clean["assignee_id"] not in EMPLOYEES:
            raise ToolError("unknown_assignee", "没有该员工", True, "可用工号：" + "、".join(sorted(EMPLOYEES)))
    return clean


# ------------------------------------------------------------------ 任务 2
def execute_idempotent(
    store: dict[str, dict[str, Any]],
    key: str,
    payload: dict[str, Any],
    action: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """幂等执行，返回 {"result": ..., "replay": bool}。

    - key 必须是非空字符串（否则 ValueError）。
    - store[key] 已存在：
        * payload 指纹相同 → **不执行 action**，返回 {"result": 缓存结果, "replay": True}
        * 指纹不同 → 抛 ToolError("idempotency_conflict", retryable=False)，
          **不得覆盖** store 里的原值。
    - store[key] 不存在：执行 action()，把 payload 指纹和结果存进 store，
      返回 {"result": 结果, "replay": False}。
    - payload 指纹用 json.dumps(payload, sort_keys=True, ensure_ascii=False) 的
      sha256 十六进制串（键顺序不同但内容相同要视为同一次请求）。
    - action 抛异常时不得写入 store。
    """
    if not isinstance(key, str) or not key.strip():
        raise ValueError("幂等键不能为空")
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    fingerprint = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    if key in store:
        prior = store[key]
        if prior["fingerprint"] != fingerprint:
            raise ToolError("idempotency_conflict", "相同幂等键的参数不一致")
        return {"result": copy.deepcopy(prior["result"]), "replay": True}
    result = action()
    store[key] = {"fingerprint": fingerprint, "result": copy.deepcopy(result)}
    return {"result": result, "replay": False}


# ------------------------------------------------------------------ 任务 3
def to_model_error(error: BaseException) -> dict[str, Any]:
    """把异常转换成回填给模型的稳定结构。

    - ToolError：{"ok": False, "code", "message", "retryable"}
      （有 hint 时加 "hint"）。
    - 其他异常：{"ok": False, "code": "internal_error",
      "message": "工具内部错误，请稍后重试或换一种方式", "retryable": False}。
      **不得**把 str(error)、traceback、文件路径透给模型——它们可能包含
      内部实现、SQL、密钥或用户隐私。
    """
    if not isinstance(error, ToolError):
        return {
            "ok": False, "code": "internal_error",
            "message": "工具内部错误，请稍后重试或换一种方式", "retryable": False,
        }
    result = {"ok": False, "code": error.code, "message": error.message, "retryable": error.retryable}
    if error.hint is not None:
        result["hint"] = error.hint
    return result


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    read_only = {"read"}
    editor = {"read", "create"}

    # ---------- 权限优先于参数：无权限时不泄露参数规则
    try:
        authorize_and_validate("create_ticket", {"whatever": 1}, read_only)
    except ToolError as error:
        assert error.code == "forbidden" and error.retryable is False
    else:
        raise AssertionError("无权限身份不应通过")

    # ---------- 正常路径 + 规范化
    args = {"title": "  打印机故障  ", "assignee_id": " e-1001 ", "priority": "urgent"}
    clean = authorize_and_validate("create_ticket", args, editor)
    assert clean == {"title": "打印机故障", "assignee_id": "e-1001", "priority": "urgent"}
    assert args["title"] == "  打印机故障  ", "不得修改输入"

    # ---------- 各类坏参数
    cases = [
        ({"title": "x", "assignee_id": "e-1001", "priority": "high"}, "invalid_enum"),
        ({"title": "x", "assignee_id": "e-9999", "priority": "low"}, "unknown_assignee"),
        ({"title": "x" * 21, "assignee_id": "e-1001", "priority": "low"}, "title_too_long"),
        ({"title": "   ", "assignee_id": "e-1001", "priority": "low"}, "invalid_arguments"),
        ({"title": "x", "assignee_id": "e-1001"}, "invalid_arguments"),
        ({"title": "x", "assignee_id": "e-1001", "priority": "low", "extra": 1}, "invalid_arguments"),
        ({"title": "x", "assignee_id": "e-1001", "priority": 1}, "invalid_arguments"),
    ]
    for bad_args, expected in cases:
        try:
            authorize_and_validate("create_ticket", bad_args, editor)
        except ToolError as error:
            assert error.code == expected, (bad_args, error.code)
        else:
            raise AssertionError(f"应当拒绝：{bad_args}")
    try:
        authorize_and_validate("nope", {}, editor)
    except ToolError as error:
        assert error.code == "unknown_tool"
    else:
        raise AssertionError("未知工具应拒绝")

    # ---------- 幂等：同键同内容只执行一次
    store: dict[str, dict[str, Any]] = {}
    calls = [0]

    def action() -> dict[str, Any]:
        calls[0] += 1
        return {"id": f"T-{calls[0]:03d}"}

    payload = {"title": "打印机故障", "priority": "urgent"}
    first = execute_idempotent(store, "k1", payload, action)
    assert first["replay"] is False and first["result"]["id"] == "T-001"
    replay = execute_idempotent(store, "k1", {"priority": "urgent", "title": "打印机故障"}, action)
    assert replay["replay"] is True and replay["result"]["id"] == "T-001"
    assert calls[0] == 1, "重放不得再次执行"

    # ---------- 同键不同内容：冲突且不覆盖
    try:
        execute_idempotent(store, "k1", {"title": "换一台", "priority": "low"}, action)
    except ToolError as error:
        assert error.code == "idempotency_conflict" and error.retryable is False
    else:
        raise AssertionError("同键不同内容应当冲突")
    assert store["k1"]["result"]["id"] == "T-001", "冲突不得覆盖原值"
    assert calls[0] == 1

    # ---------- action 失败不写入
    def boom() -> dict[str, Any]:
        raise RuntimeError("db down")

    try:
        execute_idempotent(store, "k2", payload, boom)
    except RuntimeError:
        pass
    else:
        raise AssertionError("应当向上抛出")
    assert "k2" not in store

    for bad_key in ("", "   ", None):
        try:
            execute_idempotent(store, bad_key, payload, action)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError("空幂等键应拒绝")

    # ---------- 错误透出：白名单 + 不泄露内部信息
    tool_error = to_model_error(ToolError("unknown_assignee", "没有该员工", retryable=True,
                                          hint="可用工号：e-1001、e-1002"))
    assert tool_error == {"ok": False, "code": "unknown_assignee", "message": "没有该员工",
                          "retryable": True, "hint": "可用工号：e-1001、e-1002"}
    leaked = to_model_error(RuntimeError("psycopg2: password=secret at /srv/app/db.py:42"))
    assert leaked["code"] == "internal_error" and leaked["retryable"] is False
    assert "secret" not in json.dumps(leaked, ensure_ascii=False)
    assert "db.py" not in json.dumps(leaked, ensure_ascii=False)

    print("验收通过 ✅")
