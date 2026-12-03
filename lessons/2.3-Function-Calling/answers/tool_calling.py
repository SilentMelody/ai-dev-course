"""2.3 编程练习：校验工具调用、执行工具并回填消息。

运行：
  python3 lessons/2.3-Function-Calling/answers/tool_calling.py

本练习不调用真实 API。完成三个 任务 后，main 会运行本地验收用例。
天气是固定样例数据，不代表当前实际天气。
"""

from __future__ import annotations

import copy
import json
import math
from typing import Any, Callable


ALLOWED_TOOLS = {"add", "get_weather"}
WEATHER_DATA = {
    "Beijing": {"temperature_c": 26, "condition": "sunny"},
    "Shanghai": {"temperature_c": 22, "condition": "cloudy"},
}


def finite_number(value: Any) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def parse_tool_call(tool_call: dict[str, Any]) -> dict[str, Any]:
    """任务 题 1：解析并校验一个工具调用，所有无效输入都抛 ValueError。

要求：
    - tool_call 是字典；id 是非空白字符串；type 必须为 "function"。
    - function 是字典；name 在 ALLOWED_TOOLS；arguments 是 JSON 字符串。
    - json.loads(arguments) 必须得到字典，不接受数组、null 等。
    - add 参数恰好含 a、b：两者是有限 int/float，拒绝 bool、NaN 和 Infinity。
    - get_weather 参数恰好含 city：它是 WEATHER_DATA 中的城市字符串。
    - 返回 {"id": 原始 ID, "name": 工具名, "arguments": 参数字典}。
    - 不修改输入；允许调用对象带额外元数据，但工具参数不能有额外字段。

提示：用 isinstance 检查形状后再取字段；用 math.isfinite 检查 float。
    """

    if not isinstance(tool_call, dict) or tool_call.get("type") != "function":
        raise ValueError("需要 function 调用")
    call_id, function = tool_call.get("id"), tool_call.get("function")
    if not isinstance(call_id, str) or not call_id.strip() or not isinstance(function, dict):
        raise ValueError("工具调用缺少 id 或 function")
    name, raw = function.get("name"), function.get("arguments")
    if not isinstance(name, str) or name not in ALLOWED_TOOLS or not isinstance(raw, str):
        raise ValueError("未知工具或参数不是 JSON 字符串")
    arguments = json.loads(raw)
    if not isinstance(arguments, dict):
        raise ValueError("工具参数必须为对象")
    if name == "add":
        if arguments.keys() != {"a", "b"} or not all(map(finite_number, arguments.values())):
            raise ValueError("add 需要两个有限数字")
    else:
        city = arguments.get("city")
        if arguments.keys() != {"city"} or not isinstance(city, str) or city not in WEATHER_DATA:
            raise ValueError("城市不在示例数据中")
    return {"id": call_id, "name": name, "arguments": arguments}


def execute_tool_call(tool_call: dict[str, Any]) -> dict[str, str]:
    """任务 题 2：校验并执行工具，返回一条可直接回填的 tool 消息。

要求：
    - 调用 parse_tool_call；只允许 add 与 get_weather，不使用 eval。
    - add 的 result 为 {"sum": a+b}；若结果不是有限数字，抛 ValueError。
    - get_weather 的 result 含 city、temperature_c、condition、source="demo"。
    - 返回 {"role": "tool", "tool_call_id": 原始 ID, "content": JSON 字符串}。
    - content 表示 {"ok": True, "result": result}，用 json.dumps 序列化。
    - 序列化使用 allow_nan=False；所有无效输入或结果统一抛 ValueError。
    - 不修改输入和 WEATHER_DATA。
    """

    call = parse_tool_call(tool_call)
    args = call["arguments"]
    if call["name"] == "add":
        try:
            total = args["a"] + args["b"]
        except OverflowError as exc:
            raise ValueError("加法结果溢出") from exc
        if not finite_number(total):
            raise ValueError("加法结果非有限数字")
        result = {"sum": total}
    else:
        city = args["city"]
        result = {"city": city, **WEATHER_DATA[city], "source": "demo"}
    return {
        "role": "tool", "tool_call_id": call["id"],
        "content": json.dumps({"ok": True, "result": result}, ensure_ascii=False, allow_nan=False),
    }


def append_tool_results(
    messages: list[dict[str, Any]], assistant_message: dict[str, Any]
) -> list[dict[str, Any]]:
    """任务 题 3：保存模型调用消息，并回填本轮全部工具结果。

要求：
    - messages 是由字典组成的列表，允许空列表。
    - assistant_message 是字典，role 为 assistant，content 缺失或为 None/str。
    - tool_calls 是非空列表；每项必须能通过 parse_tool_call，ID 不能重复。
    - 先校验本轮全部调用，再执行工具；无效结构/参数统一抛 ValueError。
    - 返回新的深拷贝历史：原 messages → 完整 assistant_message → 全部 tool 结果。
    - 结果顺序与 tool_calls 顺序一致，不修改任一输入或其嵌套对象。

提示：用 copy.deepcopy 保留完整 assistant 消息，不要只复制 role/content。
    """

    if not isinstance(messages, list) or any(not isinstance(m, dict) for m in messages):
        raise ValueError("messages 必须是字典列表")
    if (not isinstance(assistant_message, dict) or assistant_message.get("role") != "assistant"
        or not isinstance(assistant_message.get("content"), (str, type(None)))):
        raise ValueError("无效的 assistant 消息")
    calls = assistant_message.get("tool_calls")
    if not isinstance(calls, list) or not calls:
        raise ValueError("需要至少一个工具调用")
    ids = [parse_tool_call(call)["id"] for call in calls]
    if len(set(ids)) != len(ids):
        raise ValueError("工具调用 ID 重复")
    return [*copy.deepcopy(messages), copy.deepcopy(assistant_message), *(execute_tool_call(call) for call in calls)]


def _make_call(call_id: str, name: str, arguments: Any) -> dict[str, Any]:
    return {
        "id": call_id,
        "type": "function",
        "function": {
            "name": name,
            "arguments": json.dumps(arguments, ensure_ascii=False),
        },
    }


def _expect_value_error(function: Callable[..., Any], *args: Any) -> None:
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError(f"{function.__name__} 未拒绝无效输入")


def main() -> None:
    messages = [{"role": "user", "content": "查询北京样例天气，并计算 12 + 30。"}]
    weather_call = _make_call("call_weather_1", "get_weather", {"city": "Beijing"})
    add_call = _make_call("call_add_1", "add", {"a": 12, "b": 30})
    assistant = {
        "role": "assistant",
        "content": None,
        "tool_calls": [weather_call, add_call],
    }
    original_messages = copy.deepcopy(messages)
    original_assistant = copy.deepcopy(assistant)
    original_weather = copy.deepcopy(WEATHER_DATA)

    model_calls = 0

    def mock_completion(history: list[dict[str, Any]]) -> dict[str, Any]:
        nonlocal model_calls
        model_calls += 1
        if history[-1]["role"] == "user":
            return {
                "choices": [{"message": copy.deepcopy(assistant), "finish_reason": "tool_calls"}]
            }
        tool_results = {
            message["tool_call_id"]: json.loads(message["content"])["result"]
            for message in history if message["role"] == "tool"
        }
        weather = tool_results["call_weather_1"]
        calculation = tool_results["call_add_1"]
        content = (
            f"{weather['city']} 样例天气：{weather['condition']}，"
            f"{weather['temperature_c']} 摄氏度；12 + 30 = {calculation['sum']}。"
        )
        return {
            "choices": [{
                "message": {"role": "assistant", "content": content}, "finish_reason": "stop"
            }]
        }

    assert parse_tool_call(add_call) == {
        "id": "call_add_1", "name": "add", "arguments": {"a": 12, "b": 30}
    }
    first_choice = mock_completion(messages)["choices"][0]
    assert first_choice["finish_reason"] == "tool_calls"
    result = append_tool_results(messages, first_choice["message"])
    assert len(result) == 4
    assert result[:1] == messages
    assert result[1] == assistant
    assert result[2]["role"] == result[3]["role"] == "tool"
    assert result[2]["tool_call_id"] == "call_weather_1"
    assert result[3]["tool_call_id"] == "call_add_1"
    assert json.loads(result[2]["content"]) == {
        "ok": True,
        "result": {
            "city": "Beijing", "temperature_c": 26,
            "condition": "sunny", "source": "demo",
        },
    }
    assert json.loads(result[3]["content"]) == {"ok": True, "result": {"sum": 42}}

    final_choice = mock_completion(result)["choices"][0]
    assert final_choice["finish_reason"] == "stop"
    assert final_choice["message"]["content"] == (
        "Beijing 样例天气：sunny，26 摄氏度；12 + 30 = 42。"
    )
    result.append(copy.deepcopy(final_choice["message"]))
    assert [message["role"] for message in result] == [
        "user", "assistant", "tool", "tool", "assistant"
    ]
    assert model_calls == 2

    invalid_calls = [
        None,
        {},
        _make_call(" ", "add", {"a": 1, "b": 2}),
        _make_call("call_unknown", "delete_file", {}),
        _make_call("call_array", "add", [1, 2]),
        _make_call("call_missing", "add", {"a": 1}),
        _make_call("call_extra", "add", {"a": 1, "b": 2, "c": 3}),
        _make_call("call_bool", "add", {"a": True, "b": 2}),
        _make_call("call_string", "add", {"a": "1", "b": 2}),
        _make_call("call_nan", "add", {"a": float("nan"), "b": 2}),
        _make_call("call_inf", "add", {"a": float("inf"), "b": 2}),
        _make_call("call_city", "get_weather", {"city": "London"}),
        _make_call("call_city_type", "get_weather", {"city": []}),
    ]
    malformed_json = copy.deepcopy(add_call)
    malformed_json["function"]["arguments"] = '{"a":'
    invalid_calls.append(malformed_json)
    invalid_type = copy.deepcopy(add_call)
    invalid_type["type"] = "other"
    invalid_calls.append(invalid_type)
    for call in invalid_calls:
        _expect_value_error(parse_tool_call, call)
        _expect_value_error(execute_tool_call, call)
    _expect_value_error(
        execute_tool_call, _make_call("call_overflow", "add", {"a": 1e308, "b": 1e308})
    )

    duplicate = copy.deepcopy(assistant)
    duplicate["tool_calls"][1]["id"] = "call_weather_1"
    _expect_value_error(append_tool_results, messages, duplicate)
    _expect_value_error(append_tool_results, None, assistant)
    _expect_value_error(append_tool_results, [None], assistant)
    _expect_value_error(append_tool_results, messages, {"role": "assistant", "tool_calls": []})
    _expect_value_error(append_tool_results, messages, dict(assistant, role="user"))
    _expect_value_error(append_tool_results, messages, dict(assistant, content=123))

    assert messages == original_messages
    assert assistant == original_assistant
    assert WEATHER_DATA == original_weather
    result[0]["content"] = "新历史中的修改"
    result[1]["tool_calls"][0]["function"]["name"] = "changed"
    assert messages == original_messages
    assert assistant == original_assistant

    print("加法结果：", execute_tool_call(add_call))
    print("天气结果：", execute_tool_call(weather_call))
    print("模型请求次数：", model_calls)
    print("最终回答：", final_choice["message"]["content"])
    print("\n验收通过：工具调用闭环、参数校验、多结果回填与输入保护均成功。")


if __name__ == "__main__":
    main()
