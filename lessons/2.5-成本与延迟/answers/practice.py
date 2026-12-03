"""第 2.5 课练习：成本与延迟的三个决策。

  1. invoice：算清一笔账（缓存折扣、输入/输出分开计价）
  2. choose_model：在延迟与质量约束下选最便宜的模型
  3. max_output_tokens：给定预算，还能生成多少字

金额一律用 Decimal，避免浮点误差在账务里累积。

完成三个 任务 后运行：
  python3 lessons/2.5-成本与延迟/answers/practice.py
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP

MILLION = Decimal(1_000_000)


# ------------------------------------------------------------------ 任务 1
def invoice(usage: dict[str, int], rates: tuple[str, str, str]) -> Decimal:
    """按用量算钱，返回美元金额。

    usage：{"input": int, "cached": int, "output": int}
      - input 是**总输入**（含缓存命中部分），cached 是其中命中缓存的部分。
    rates：(input_per_m, cached_per_m, output_per_m)，单位：美元 / 百万 token。

    规则：
    - 三个计数必须是非负整数（bool 不算），cached <= input；否则 ValueError。
    - 三个单价必须是非负十进制字符串（可被 Decimal 解析）；否则 ValueError。
    - 计费：(input - cached) * input_rate + cached * cached_rate + output * output_rate，
      整体除以 1e6。
    - 返回保留 6 位小数的 Decimal。
    """
    keys = ("input", "cached", "output")
    if not isinstance(usage, dict) or any(type(usage.get(key)) is not int or usage[key] < 0 for key in keys):
        raise ValueError("token 数必须是非负整数")
    if not isinstance(rates, tuple) or len(rates) != 3 or any(not isinstance(rate, str) for rate in rates):
        raise ValueError("需要三项十进制字符串费率")
    try:
        fresh_rate, cached_rate, output_rate = map(Decimal, rates)
    except InvalidOperation as exc:
        raise ValueError("费率无效") from exc
    total, cached, output = (usage[key] for key in keys)
    if cached > total or any(not rate.is_finite() or rate < 0 for rate in (fresh_rate, cached_rate, output_rate)):
        raise ValueError("缓存用量或费率无效")
    cost = ((total - cached) * fresh_rate + cached * cached_rate + output * output_rate) / MILLION
    return cost.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


# ------------------------------------------------------------------ 任务 2
def choose_model(models: list[dict], max_latency_ms: int, min_quality: float) -> str | None:
    """在满足约束的模型里选最便宜的；没有满足的返回 None。

    每个模型：{"name": str, "latency_ms": int > 0, "quality": 0~1,
              "price": 每百万输出 token 的美元数（数字）}
    约束：latency_ms <= max_latency_ms 且 quality >= min_quality。
    并列时按 name 升序取第一个。models 为空 → ValueError。
    """
    if not models:
        raise ValueError("需要至少一个模型")
    eligible = [m for m in models if m["latency_ms"] <= max_latency_ms and m["quality"] >= min_quality]
    best = min(eligible, key=lambda m: (m["price"], m["name"]), default=None)
    return best["name"] if best else None


# ------------------------------------------------------------------ 任务 3
def max_output_tokens(budget: Decimal, prompt_tokens: int,
                      input_per_m: Decimal, output_per_m: Decimal) -> int | None:
    """在预算内最多能生成多少 token；预算不够付输入时返回 None。

    - budget 必须 >= 0，prompt_tokens 必须是非负整数，单价必须 > 0；否则 ValueError。
    - 先扣输入成本，剩余预算全部用于输出，向下取整。
    - 剩余预算 < 0 → 返回 None；等于 0 → 返回 0。
    """
    if (type(prompt_tokens) is not int or prompt_tokens < 0
        or any(not isinstance(value, Decimal) or not value.is_finite() for value in (budget, input_per_m, output_per_m))
        or budget < 0 or input_per_m <= 0 or output_per_m <= 0):
        raise ValueError("预算或费率无效")
    remaining = budget * MILLION - prompt_tokens * input_per_m
    if remaining < 0:
        return None
    return int((remaining / output_per_m).to_integral_value(rounding=ROUND_FLOOR))


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    rates = ("0.50", "0.10", "2.00")
    # (1000-600)*0.5 + 600*0.1 + 200*2 = 660 → 0.00066
    assert invoice({"input": 1000, "cached": 600, "output": 200}, rates) == Decimal("0.00066")
    assert invoice({"input": 0, "cached": 0, "output": 0}, rates) == Decimal("0.000000")
    try:
        invoice({"input": 1, "cached": 2, "output": 0}, rates)
    except ValueError:
        pass
    else:
        raise AssertionError("缓存计数超限")
    for bad in ({"input": -1, "cached": 0, "output": 0},
                {"input": 1, "cached": 0, "output": 1.5},
                {"input": True, "cached": 0, "output": 0}):
        try:
            invoice(bad, rates)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")
    for bad_rates in (("x", "0", "0"), ("1", "-1", "0")):
        try:
            invoice({"input": 1, "cached": 0, "output": 0}, bad_rates)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝费率：{bad_rates}")

    # ---------- choose_model
    models = [
        {"name": "fast", "latency_ms": 400, "quality": 0.70, "price": 0.6},
        {"name": "smart", "latency_ms": 1200, "quality": 0.92, "price": 2.0},
        {"name": "cheap", "latency_ms": 900, "quality": 0.80, "price": 0.2},
        {"name": "cheaper", "latency_ms": 3000, "quality": 0.80, "price": 0.1},
    ]
    assert choose_model(models, max_latency_ms=1000, min_quality=0.75) == "cheap"
    assert choose_model(models, max_latency_ms=5000, min_quality=0.9) == "smart"
    assert choose_model(models, max_latency_ms=100, min_quality=0.0) is None
    assert choose_model(models, max_latency_ms=1000, min_quality=0.95) is None
    tie = [{"name": "b", "latency_ms": 1, "quality": 1, "price": 1},
           {"name": "a", "latency_ms": 1, "quality": 1, "price": 1}]
    assert choose_model(tie, 10, 0) == "a", "并列按 name 升序"
    try:
        choose_model([], 1000, 0)
    except ValueError:
        pass
    else:
        raise AssertionError("空模型列表应拒绝")

    # ---------- max_output_tokens
    # 预算 0.01，输入 1000 token * 0.5/M = 0.0005，剩 0.0095；输出 2/M → 4750 token
    assert max_output_tokens(Decimal("0.01"), 1000, Decimal("0.5"), Decimal("2")) == 4750
    assert max_output_tokens(Decimal("0"), 0, Decimal("0.5"), Decimal("2")) == 0
    assert max_output_tokens(Decimal("0.0001"), 1000, Decimal("0.5"), Decimal("2")) is None
    for bad_args in ((Decimal("-1"), 1, Decimal("1"), Decimal("1")),
                     (Decimal("1"), -1, Decimal("1"), Decimal("1")),
                     (Decimal("1"), 1, Decimal("0"), Decimal("1"))):
        try:
            max_output_tokens(*bad_args)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_args}")

    print("验收通过 ✅")
