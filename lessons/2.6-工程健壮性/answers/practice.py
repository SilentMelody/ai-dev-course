"""第 2.6 课练习：重试、退避与限流。

三个必须写在客户端侧的护栏：
  1. 哪些错误该重试（重试 401 只会浪费钱和时间）
  2. 退避怎么算（指数 + 上限，别把服务打垮）
  3. 并发/速率怎么限（令牌桶，别让自己成为攻击源）

完成三个 任务 后运行：
  python3 lessons/2.6-工程健壮性/answers/practice.py
"""

from __future__ import annotations

import math
import time
from typing import Callable

RETRYABLE = {408, 425, 429, 500, 502, 503, 504}


# ------------------------------------------------------------------ 任务 1
def classify_error(status: int, retry_after: str | None = None) -> dict[str, object]:
    """把 HTTP 状态码翻译成"要不要重试、等多久"。

    返回 {"retryable": bool, "delay_s": float | None, "reason": str}。
    要求：
    - status 必须是 100~599 的整数（bool 不算），否则 ValueError。
    - 429 且 retry_after 是合法非负数字字符串时，delay_s 用它（秒）；
      429 但 retry_after 非法/缺失时 delay_s 为 None（由退避算法决定）。
    - 5xx 中只有 RETRYABLE 里的可重试；其他 5xx 视为不可重试（可能是代码 bug）。
    - 2xx → reason "ok"；4xx 默认不可重试。
    - reason 用简短英文标识，如 "rate_limited" / "server_error" / "client_error"。
    """
    if type(status) is not int or not 100 <= status <= 599:
        raise ValueError("无效 HTTP 状态码")
    delay = None
    if status == 429:
        reason = "rate_limited"
        try:
            seconds = float(retry_after) if isinstance(retry_after, str) else -1.0
            if math.isfinite(seconds) and seconds >= 0:
                delay = seconds
        except ValueError:
            pass
    elif status >= 500:
        reason = "server_error"
    elif status >= 400:
        reason = "client_error"
    elif 200 <= status < 300:
        reason = "ok"
    else:
        reason = "other"
    return {"retryable": status in RETRYABLE, "delay_s": delay, "reason": reason}


# ------------------------------------------------------------------ 任务 2
def backoff_delays(attempts: int, base: float = 0.5, cap: float = 8.0) -> list[float]:
    """生成每次重试前的等待秒数：[base, base*2, base*4, ...]，不超过 cap。

    要求：
    - attempts 必须是非负整数；base 必须 > 0；cap 必须 >= base；否则 ValueError。
    - 返回长度为 attempts 的列表，最后一个元素不超过 cap。
    """
    if type(attempts) is not int or attempts < 0 or not 0 < base <= cap or not math.isfinite(cap):
        raise ValueError("重试参数无效")
    delays = []
    delay = base
    for _ in range(attempts):
        delays.append(delay)
        delay = min(cap, delay * 2)
    return delays


# ------------------------------------------------------------------ 任务 3
class TokenBucket:
    """简单的令牌桶限流器。

    - capacity 必须是正数；refill_per_second 必须 >= 0；否则 ValueError。
    - clock 是注入的时间函数（测试里用假时钟），默认 time.monotonic。
    - allow(n=1)：
        * 先按经过时间补充令牌（最多补到 capacity）；
        * n 必须是正整数（bool 不算），且 n <= capacity，否则 ValueError；
        * 令牌足够则扣减并返回 True，否则返回 False（不扣）。
    """

    def __init__(self, capacity: float, refill_per_second: float,
                 clock: Callable[[], float] = time.monotonic) -> None:
        if not math.isfinite(capacity) or capacity <= 0 or not math.isfinite(refill_per_second) or refill_per_second < 0:
            raise ValueError("令牌桶参数无效")
        self.capacity = capacity
        self.rate = refill_per_second
        self.clock = clock
        self.updated_at = clock()
        self._tokens = capacity

    def allow(self, n: int = 1) -> bool:
        if type(n) is not int or not 0 < n <= self.capacity:
            raise ValueError("请求令牌数量无效")
        now = self.clock()
        elapsed = max(0, now - self.updated_at)
        self.updated_at = max(now, self.updated_at)
        self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
        if self._tokens < n:
            return False
        self._tokens -= n
        return True

    @property
    def tokens(self) -> float:
        return self._tokens


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    # ---------- classify_error
    assert classify_error(200) == {"retryable": False, "delay_s": None, "reason": "ok"}
    assert classify_error(401)["retryable"] is False
    assert classify_error(404)["reason"] == "client_error"
    assert classify_error(429)["reason"] == "rate_limited"
    assert classify_error(429, "3")["delay_s"] == 3.0
    assert classify_error(429, "abc")["delay_s"] is None
    assert classify_error(429, "-1")["delay_s"] is None
    assert classify_error(503)["retryable"] is True
    assert classify_error(501)["retryable"] is False, "501 通常是实现缺失"
    for bad in (99, 600, 1.5, True):
        try:
            classify_error(bad)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法状态码：{bad!r}")

    # ---------- backoff_delays
    assert backoff_delays(4) == [0.5, 1.0, 2.0, 4.0]
    assert backoff_delays(6) == [0.5, 1.0, 2.0, 4.0, 8.0, 8.0]
    assert backoff_delays(0) == []
    assert backoff_delays(3, base=1, cap=3) == [1, 2, 3]
    for bad in ((-1, 0.5, 8), (1, 0, 8), (1, 5, 1)):
        try:
            backoff_delays(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")

    # ---------- TokenBucket
    now = [0.0]
    bucket = TokenBucket(capacity=3, refill_per_second=1.0, clock=lambda: now[0])
    assert bucket.allow() and bucket.allow() and bucket.allow()
    assert bucket.allow() is False, "令牌耗尽"
    now[0] = 1.0
    assert bucket.allow() is True, "1 秒补 1 个"
    assert bucket.allow() is False
    now[0] = 100.0
    assert bucket.tokens <= 3.0, "补充不能超过容量"
    assert bucket.allow(3) is True

    try:
        bucket.allow(4)
    except ValueError:
        pass
    else:
        raise AssertionError("n 大于容量应拒绝")
    for bad_n in (0, -1, 1.5, True):
        try:
            bucket.allow(bad_n)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 n：{bad_n!r}")

    for bad_init in ((0, 1), (-1, 1), (1, -0.1)):
        try:
            TokenBucket(*bad_init)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad_init}")

    print("验收通过 ✅")
