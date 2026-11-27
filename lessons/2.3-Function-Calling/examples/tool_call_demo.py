"""本地示例：校验工具调用、执行白名单工具、回填结果并生成最终回答。

无需 API Key，不产生 API 消耗。天气是固定的教学样例，不是实时数据。
"""

from __future__ import annotations

from copy import deepcopy
import json
import math
from typing import Any, Callable


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add",
            "description": "计算两个有限数值的和。",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "number", "description": "第一个数值"},
                    "b": {"type": "number", "description": "第二个数值"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "获取固定的教学样例天气，不是实时天气。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "enum": ["Beijing", "Shanghai"]},
                },
                "required": ["city"],
                "additionalProperties": False,
            },
        },
    },
]


def validate_number(value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("add 参数必须是 int 或 float，不能是 bool")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("数值必须有限，不能是 NaN 或 Infinity")


def add(a: int | float, b: int | float) -> dict[str, int | float]:
    validate_number(a)
    validate_number(b)
    try:
        total = a + b
    except OverflowError as error:
        raise ValueError("求和结果过大，无法安全处理") from error
    validate_number(total)
    return {"sum": total}


def get_weather(city: str) -> dict[str, Any]:
    weather = {
        "Beijing": {"temperature_c": 26, "condition": "sunny"},
        "Shanghai": {"temperature_c": 22, "condition": "cloudy"},
    }
    if not isinstance(city, str) or city not in weather:
        raise ValueError("city 只支持 Beijing 或 Shanghai")
    return {"city": city, **weather[city], "source": "demo"}


TOOL_FUNCTIONS = {"add": add, "get_weather": get_weather}


def reject_json_constant(value: str) -> None:
    raise ValueError(f"arguments 不能包含非标准 JSON 数值：{value}")


def unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"arguments 包含重复字段：{key}")
        result[key] = value
    return result


def parse_tool_call(call: Any) -> dict[str, Any]:
    if not isinstance(call, dict):
        raise ValueError("tool call 必须是对象")
    call_id = call.get("id")
    if not isinstance(call_id, str) or not call_id.strip():
        raise ValueError("tool call 的 id 必须是非空字符串")
    if call.get("type") != "function":
        raise ValueError("本课只支持 type=function 的工具调用")
    function = call.get("function")
    if not isinstance(function, dict):
        raise ValueError("tool call 的 function 必须是对象")
    name = function.get("name")
    if not isinstance(name, str) or name not in TOOL_FUNCTIONS:
        raise ValueError("工具名称不在白名单中")
    raw_arguments = function.get("arguments")
    if not isinstance(raw_arguments, str):
        raise ValueError("function.arguments 必须是 JSON 字符串")
    try:
        arguments = json.loads(
            raw_arguments,
            parse_constant=reject_json_constant,
            object_pairs_hook=unique_json_object,
        )
    except (ValueError, OverflowError, RecursionError) as error:
        raise ValueError(f"无法解析 function.arguments：{error}") from error
    if not isinstance(arguments, dict):
        raise ValueError("function.arguments 解析后必须是 JSON 对象")

    if name == "add":
        if set(arguments) != {"a", "b"}:
            raise ValueError("add 参数必须恰好包含 a 和 b")
        validate_number(arguments["a"])
        validate_number(arguments["b"])
    else:
        if set(arguments) != {"city"}:
            raise ValueError("get_weather 参数必须恰好包含 city")
        city = arguments["city"]
        if not isinstance(city, str) or city not in {"Beijing", "Shanghai"}:
            raise ValueError("city 只支持 Beijing 或 Shanghai")
    return {"id": call_id, "name": name, "arguments": arguments}


def execute_tool_call(call: Any) -> dict[str, Any]:
    parsed = parse_tool_call(call)
    result = TOOL_FUNCTIONS[parsed["name"]](**parsed["arguments"])
    return {
        "role": "tool",
        "tool_call_id": parsed["id"],
        "content": json.dumps({"ok": True, "result": result}, ensure_ascii=False, allow_nan=False),
    }


def validate_assistant_message(message: Any) -> None:
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("模型消息的 role 必须是 assistant")
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise ValueError("assistant.content 必须是字符串或 None")


def append_tool_results(
    messages: list[dict[str, Any]], assistant_message: dict[str, Any]
) -> list[dict[str, Any]]:
    if not isinstance(messages, list) or not all(isinstance(item, dict) for item in messages):
        raise ValueError("messages 必须是由字典组成的列表")
    validate_assistant_message(assistant_message)
    calls = assistant_message.get("tool_calls")
    if not isinstance(calls, list) or not calls:
        raise ValueError("assistant.tool_calls 必须是非空列表")

    # 先校验整批调用的结构和参数，再执行工具。
    parsed_calls = [parse_tool_call(call) for call in calls]
    ids = [call["id"] for call in parsed_calls]
    if len(ids) != len(set(ids)):
        raise ValueError("同一条 assistant 消息中的 tool call id 不能重复")
    tool_results = [execute_tool_call(call) for call in calls]
    history = deepcopy(messages)
    history.append(deepcopy(assistant_message))
    history.extend(tool_results)
    return history


def run_tool_loop(
    messages: list[dict[str, Any]],
    request_completion: Callable[[dict[str, Any]], dict[str, Any]],
    max_rounds: int = 4,
) -> dict[str, Any]:
    if not isinstance(messages, list) or not all(isinstance(item, dict) for item in messages):
        raise ValueError("messages 必须是由字典组成的列表")
    if isinstance(max_rounds, bool) or not isinstance(max_rounds, int) or max_rounds < 1:
        raise ValueError("max_rounds 必须是正整数")
    history = deepcopy(messages)
    for model_calls in range(1, max_rounds + 1):
        body = {
            "messages": deepcopy(history),
            "tools": deepcopy(TOOLS),
            "tool_choice": "auto",
            "stream": False,
        }
        data = request_completion(body)
        if not isinstance(data, dict):
            raise ValueError("模型响应必须是对象")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError("模型响应缺少有效的 choices[0]")
        choice = choices[0]
        finish_reason = choice.get("finish_reason")
        if finish_reason == "length":
            raise ValueError("模型输出被 token 上限截断，不能执行工具或接受最终答案")
        message = choice.get("message")
        validate_assistant_message(message)
        calls = message.get("tool_calls")
        if calls is not None and not isinstance(calls, list):
            raise ValueError("assistant.tool_calls 必须是列表或 None")
        if calls:
            if finish_reason != "tool_calls":
                raise ValueError("带工具调用的响应必须以 finish_reason=tool_calls 结束")
            history = append_tool_results(history, message)
            continue
        content = message.get("content")
        if finish_reason != "stop" or not isinstance(content, str) or not content.strip():
            raise ValueError("最终答案必须以 stop 结束且 content 非空")
        history.append(deepcopy(message))
        return {"content": content, "messages": history, "model_calls": model_calls}
    raise RuntimeError(f"已达到 {max_rounds} 次模型请求上限，仍未得到最终答案")


def main() -> None:
    messages = [
        {"role": "system", "content": "你是简洁的助手。天气工具只提供教学样例，回答时说明这一点。"},
        {"role": "user", "content": "查询 Beijing 的示例天气，并计算 12 + 30。"},
    ]
    assistant_message = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_weather_1",
                "type": "function",
                "function": {"name": "get_weather", "arguments": '{"city":"Beijing"}'},
            },
            {
                "id": "call_add_1",
                "type": "function",
                "function": {"name": "add", "arguments": '{"a":12,"b":30}'},
            },
        ],
    }

    def mock_completion(body: dict[str, Any]) -> dict[str, Any]:
        if body["messages"][-1]["role"] == "user":
            return {"choices": [{"message": deepcopy(assistant_message), "finish_reason": "tool_calls"}]}
        results = [json.loads(message["content"])["result"] for message in body["messages"] if message["role"] == "tool"]
        weather, calculation = results
        content = f"教学样例中，{weather['city']} 天气为 {weather['condition']}、{weather['temperature_c']} 摄氏度；12 + 30 = {calculation['sum']}。"
        return {"choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}]}

    result = run_tool_loop(messages, mock_completion)
    assert len(messages) == 2
    assert result["model_calls"] == 2
    assert [item["tool_call_id"] for item in result["messages"] if item["role"] == "tool"] == ["call_weather_1", "call_add_1"]
    print("=== 完整往返 messages ===")
    print(json.dumps(result["messages"], ensure_ascii=False, indent=2))
    print("\n模型请求次数：", result["model_calls"])
    print("最终回答：", result["content"])

    unknown_call = deepcopy(assistant_message["tool_calls"][0])
    unknown_call["function"]["name"] = "run_shell"
    bad_json_call = deepcopy(assistant_message["tool_calls"][1])
    bad_json_call["function"]["arguments"] = '{"a":12,"b":'

    def length_completion(body: dict[str, Any]) -> dict[str, Any]:
        return {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [bad_json_call]}, "finish_reason": "length"}]}

    def endless_completion(body: dict[str, Any]) -> dict[str, Any]:
        return {"choices": [{"message": deepcopy(assistant_message), "finish_reason": "tool_calls"}]}

    checks = [
        ("未知工具", lambda: execute_tool_call(unknown_call)),
        ("不完整 arguments JSON", lambda: execute_tool_call(bad_json_call)),
        ("length 截断", lambda: run_tool_loop(messages, length_completion)),
        ("持续调用超过模型请求上限", lambda: run_tool_loop(messages, endless_completion, max_rounds=2)),
    ]
    print("\n=== 拒绝不完整或非法调用 ===")
    for title, action in checks:
        try:
            action()
        except (ValueError, RuntimeError) as error:
            print(f"{title}：已拒绝，{error}")
        else:
            raise AssertionError(f"{title} 应被拒绝")


if __name__ == "__main__":
    main()
