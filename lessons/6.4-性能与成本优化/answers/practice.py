"""第 6.4 课练习：降本三件套（路由、缓存、压缩）。

顺序很重要：
  1. 先路由：简单任务别用贵模型（省得最多）
  2. 再缓存：相同输入别重复付费（确定性任务收益最大）
  3. 后压缩：上下文别带无关内容（影响延迟与 token）

完成三个 任务 后运行：
  python3 lessons/6.4-性能与成本优化/answers/practice.py
"""

from __future__ import annotations

import hashlib
import json
import math
import re


# ------------------------------------------------------------------ 任务 1
def finite_number(value) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def route_model(task: dict, models: list[dict]) -> str | None:
    """按任务复杂度选模型，返回模型名；没有满足约束的返回 None。

    task：{"complexity": "low"|"medium"|"high", "max_cost_per_m": float}
    model：{"name": "fast", "quality": 0~1, "cost_per_m": float}

    规则：
    - 参数非法 → ValueError。
    - 先过滤 cost_per_m <= max_cost_per_m。
    - low：在 quality >= 0.5 里选 cost 最低；同价按 name 升序。
    - medium：在 quality >= 0.75 里选 cost 最低；同价按 name 升序。
    - high：选 quality 最高；同质量选 cost 最低；再同则 name 升序。
    - 过滤后为空 → None。
    """
    if not isinstance(task, dict) or not isinstance(models, list) or not models:
        raise ValueError("任务或模型列表无效")
    complexity, ceiling = task.get("complexity"), task.get("max_cost_per_m")
    if complexity not in ("low", "medium", "high") or not finite_number(ceiling) or ceiling < 0:
        raise ValueError("任务复杂度或费用上限无效")
    eligible = []
    for model in models:
        if not isinstance(model, dict):
            raise ValueError("模型必须为字典")
        name, quality, price = model.get("name"), model.get("quality"), model.get("cost_per_m")
        if (not isinstance(name, str) or not name.strip() or not finite_number(quality)
            or not 0 <= quality <= 1 or not finite_number(price) or price < 0):
            raise ValueError("模型的名称、质量或费率无效")
        minimum = {"low": 0.5, "medium": 0.75, "high": 0.0}[complexity]
        if price <= ceiling and quality >= minimum:
            priority = (-quality, price, name) if complexity == "high" else (0, price, name)
            eligible.append(priority)
    return min(eligible)[2] if eligible else None


# ------------------------------------------------------------------ 任务 2
def cache_key(model: str, system: str, user: str, temperature: float) -> str:
    """生成稳定的缓存键（sha256 十六进制）。

    要求：
    - 四个参数类型必须正确（字符串非空、temperature 是 0~2 的有限数），否则 ValueError。
    - 对空白做规范化：连续空白压成一个空格、首尾去空白，大小写**保持不变**。
    - 用 json.dumps(..., sort_keys=True, ensure_ascii=False) 序列化后取 sha256。
    - 相同语义的输入必须得到相同 key。
    """
    if any(not isinstance(value, str) or not value.strip() for value in (model, system, user)):
        raise ValueError("模型与提示词不能为空")
    if not finite_number(temperature) or not 0 <= temperature <= 2:
        raise ValueError("temperature 无效")
    data = {key: " ".join(value.split()) for key, value in (("model", model), ("system", system), ("user", user))}
    data["temperature"] = float(temperature)
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


# ------------------------------------------------------------------ 任务 3
def compress_history(messages: list[dict], max_tokens: int, estimate) -> list[dict]:
    """压缩历史到预算内，返回新列表，不修改输入。

    策略：
    1. 保留所有 system 消息与最后一条 user 消息（这些不能丢）。
    2. 其余消息从**最旧**开始丢弃，直到 estimate(总文本) <= max_tokens。
    3. 仍然超预算 → 把最后一条 user 的内容截断（保留尾部），前面加 "…"。
       用 estimate 判断截断长度，不要假设字符与 token 的固定比例。
    4. 如果连 system 都超预算 → ValueError。

    messages 每项 {"role": str, "content": str}；estimate(text) -> int。
    """
    if type(max_tokens) is not int or max_tokens < 0:
        raise ValueError("输入预算无效")
    for message in messages:
        if (not isinstance(message, dict) or not isinstance(message.get("role"), str)
            or not isinstance(message.get("content"), str)):
            raise ValueError("消息格式无效")
    last_user = next((i for i in reversed(range(len(messages))) if messages[i]["role"] == "user"), None)
    system = "".join(message["content"] for message in messages if message["role"] == "system")
    if estimate(system) > max_tokens:
        raise ValueError("系统消息已超预算")
    kept = {i: message.copy() for i, message in enumerate(messages)}

    def within_budget() -> bool:
        return estimate("".join(message["content"] for message in kept.values())) <= max_tokens

    for i, message in enumerate(messages):
        if within_budget():
            break
        if i != last_user and message["role"] != "system":
            del kept[i]
    if not within_budget():
        original = kept[last_user]["content"]
        for i in range(1, len(original) + 1):
            kept[last_user]["content"] = "…" + original[i:]
            if within_budget():
                break
        else:
            raise ValueError("预算无法容纳用户消息的截断标记")
    return list(kept.values())


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    models = [
        {"name": "tiny", "quality": 0.55, "cost_per_m": 0.1},
        {"name": "small", "quality": 0.78, "cost_per_m": 0.4},
        {"name": "large", "quality": 0.95, "cost_per_m": 2.0},
        {"name": "huge", "quality": 0.99, "cost_per_m": 5.0},
    ]
    assert route_model({"complexity": "low", "max_cost_per_m": 1}, models) == "tiny"
    assert route_model({"complexity": "medium", "max_cost_per_m": 1}, models) == "small"
    assert route_model({"complexity": "high", "max_cost_per_m": 3}, models) == "large"
    assert route_model({"complexity": "high", "max_cost_per_m": 10}, models) == "huge"
    assert route_model({"complexity": "low", "max_cost_per_m": 0.05}, models) is None
    for bad_task in ({"complexity": "weird", "max_cost_per_m": 1},
                     {"complexity": "low", "max_cost_per_m": -1}):
        try:
            route_model(bad_task, models)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_task}")
    try:
        route_model({"complexity": "low", "max_cost_per_m": 1}, [])
    except ValueError:
        pass
    else:
        raise AssertionError("空模型列表应拒绝")

    # ---------- cache_key
    first = cache_key("m", "你是客服", "退款多久", 0)
    assert first == cache_key("m", "  你是客服 ", "退款多久  ", 0.0), "空白应规范化"
    assert first != cache_key("m", "你是客服", "退款多久", 0.7), "温度不同不能共用缓存"
    assert len(first) == 64 and re.fullmatch(r"[0-9a-f]{64}", first)
    for bad in (("", "s", "u", 0), ("m", "s", "u", 3), ("m", "s", "u", math.nan)):
        try:
            cache_key(*bad)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- compress_history
    estimate = lambda text: max(1, len(text) // 2)  # noqa: E731
    history = [
        {"role": "system", "content": "你是客服"},
        {"role": "user", "content": "旧问题" * 10},
        {"role": "assistant", "content": "旧回答" * 10},
        {"role": "user", "content": "新问题" * 5},
    ]
    compressed = compress_history(history, max_tokens=15, estimate=estimate)
    assert compressed[0] == {"role": "system", "content": "你是客服"}
    assert compressed[-1] == {"role": "user", "content": "新问题" * 5}
    assert len(compressed) == 2, compressed
    assert len(history) == 4, "不得修改输入"

    tight = compress_history(history, max_tokens=8, estimate=estimate)
    assert tight[0]["role"] == "system"
    assert tight[-1]["content"].startswith("…"), tight
    assert estimate("".join(row["content"] for row in tight)) <= 8

    try:
        compress_history(history, max_tokens=1, estimate=estimate)
    except ValueError:
        pass
    else:
        raise AssertionError("system 放不下应拒绝")

    print("验收通过 ✅")
