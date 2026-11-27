"""第 6.4 课练习：降本三件套（路由、缓存、压缩）。

顺序很重要：
  1. 先路由：简单任务别用贵模型（省得最多）
  2. 再缓存：相同输入别重复付费（确定性任务收益最大）
  3. 后压缩：上下文别带无关内容（影响延迟与 token）

完成三个 TODO 后运行：
  python3 lessons/6.4-性能与成本优化/exercise/practice.py
"""

from __future__ import annotations

import hashlib
import json
import math
import re


# ------------------------------------------------------------------ TODO 1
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
    raise NotImplementedError("请完成 route_model")


# ------------------------------------------------------------------ TODO 2
def cache_key(model: str, system: str, user: str, temperature: float) -> str:
    """生成稳定的缓存键（sha256 十六进制）。

    要求：
    - 四个参数类型必须正确（字符串非空、temperature 是 0~2 的有限数），否则 ValueError。
    - 对空白做规范化：连续空白压成一个空格、首尾去空白，大小写**保持不变**。
    - 用 json.dumps(..., sort_keys=True, ensure_ascii=False) 序列化后取 sha256。
    - 相同语义的输入必须得到相同 key。
    """
    raise NotImplementedError("请完成 cache_key")


# ------------------------------------------------------------------ TODO 3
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
    raise NotImplementedError("请完成 compress_history")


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
