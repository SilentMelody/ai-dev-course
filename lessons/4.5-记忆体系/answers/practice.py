"""第 4.5 课练习：一个可解释的记忆存储。

Agent 的记忆不是"把聊天记录塞进向量库"，而是三件具体的事：
  1. 写入时去重、合并、给重要度
  2. 召回时按"相关 + 重要 + 新鲜"打分
  3. 过期/低价值记忆要能清理（否则上下文永远在膨胀）

完成三个 任务 后运行：
  python3 lessons/4.5-记忆体系/answers/practice.py
"""

from __future__ import annotations

import copy
import math
import time
from typing import Any, Callable


def validate_terms(terms: list[str]) -> None:
    if not isinstance(terms, list) or not terms or any(
        not isinstance(term, str) or not term.strip() for term in terms
    ):
        raise ValueError("terms 必须是非空词项列表")


class MemoryStore:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._items: dict[str, dict[str, Any]] = {}

    # -------------------------------------------------------------- 任务 1
    def write(self, item_id: str, text: str, terms: list[str], importance: int) -> None:
        """写入或合并一条记忆。

        要求：
        - item_id 非空字符串；text 去空白后非空；importance 是 1~5 的整数；
          terms 是非空字符串列表（自动去重、保序）；否则 ValueError。
        - 新记忆保存 created_at = updated_at = clock()。
        - 同 id 再次写入：text/terms 更新为新值，updated_at 更新，
          importance 取**新旧较大值**，created_at 保持不变。
        """
        validate_terms(terms)
        if (not isinstance(item_id, str) or not item_id.strip() or not isinstance(text, str)
            or not text.strip() or type(importance) is not int or not 1 <= importance <= 5):
            raise ValueError("记忆的 ID、正文或重要度无效")
        now = self._clock()
        previous = self._items.get(item_id, {})
        self._items[item_id] = {
            "id": item_id, "text": text, "terms": list(dict.fromkeys(terms)),
            "importance": max(importance, previous.get("importance", 0)),
            "created_at": previous.get("created_at", now), "updated_at": now,
        }

    # -------------------------------------------------------------- 任务 2
    def recall(self, terms: list[str], k: int = 3,
               min_importance: int = 1) -> list[dict[str, Any]]:
        """按分数召回，返回 [{"id","text","score"}, ...]。

        打分（固定公式，便于测试）：
          overlap = |查询词 ∩ 记忆词|
          recency = 1 / (1 + (now - updated_at) / 86400)   # 一天内接近 1
          score   = 2 * overlap + 0.5 * importance + recency
        要求：
        - terms 必须是非空字符串列表；k 是非负整数；min_importance 是 1~5 的整数。
        - 只召回 overlap > 0 且 importance >= min_importance 的记忆。
        - 按 score 降序、同分按 id 升序；最多 k 条。
        - score 保留 4 位小数；返回深拷贝，不暴露内部结构。
        """
        validate_terms(terms)
        if type(k) is not int or k < 0 or type(min_importance) is not int or not 1 <= min_importance <= 5:
            raise ValueError("召回数量或最小重要度无效")
        now = self._clock()
        query = set(terms)
        scored = []
        for item in self._items.values():
            overlap = len(query.intersection(item["terms"]))
            if overlap and item["importance"] >= min_importance:
                age_days = max(0, now - item["updated_at"]) / 86400
                value = 2 * overlap + 0.5 * item["importance"] + 1 / (1 + age_days)
                scored.append({"id": item["id"], "text": item["text"], "score": value})
        scored.sort(key=lambda item: (-item["score"], item["id"]))
        return [{**item, "score": round(item["score"], 4)} for item in scored[:k]]

    # -------------------------------------------------------------- 任务 3
    def forget(self, max_age_seconds: float, max_importance: int) -> int:
        """删除"又旧又不重要"的记忆，返回删除条数。

        条件：now - updated_at > max_age_seconds 且 importance <= max_importance。
        要求：max_age_seconds >= 0；max_importance 是 1~5 的整数；否则 ValueError。
        """
        if (type(max_age_seconds) not in (int, float) or not math.isfinite(max_age_seconds)
            or max_age_seconds < 0 or type(max_importance) is not int or not 1 <= max_importance <= 5):
            raise ValueError("清理阈值无效")
        now = self._clock()
        expired = [
            key for key, item in self._items.items()
            if now - item["updated_at"] > max_age_seconds and item["importance"] <= max_importance
        ]
        for key in expired:
            del self._items[key]
        return len(expired)


# ------------------------------------------------------------------ 验收
if __name__ == "__main__":
    now = [0.0]
    store = MemoryStore(clock=lambda: now[0])
    store.write("u1", "用户偏好深色主题", ["主题", "深色"], 3)
    store.write("u2", "用户要求回答简短", ["风格", "简短"], 4)
    store.write("u3", "用户所在城市是上海", ["城市", "上海"], 2)

    assert store.recall(["主题"], k=1)[0]["id"] == "u1"
    assert store.recall(["主题", "风格"], k=2)[0]["score"] > 0

    # 合并：同 id 更新文本，重要度取最大，created_at 不变
    store.write("u1", "用户偏好浅色主题", ["主题", "浅色"], 5)
    assert store.recall(["浅色"], k=1)[0]["text"] == "用户偏好浅色主题"
    assert store._items["u1"]["importance"] == 5
    assert store.recall(["主题"], k=1)[0]["score"] > 0

    # 时间衰减：一整天后分数下降
    before = store.recall(["主题"], k=1)[0]["score"]
    now[0] = 86400.0
    after = store.recall(["主题"], k=1)[0]["score"]
    assert after < before, (before, after)

    # 删除：旧且不重要
    now[0] = 10 * 86400.0
    assert store.forget(max_age_seconds=86400, max_importance=4) == 2, "u2、u3 被清"
    assert store.recall(["风格"], k=1) == [], "u2 已被清除"

    # 参数校验
    for bad in (("", "x", ["a"], 1), ("id", "   ", ["a"], 1),
                ("id", "x", [], 1), ("id", "x", ["a"], 0), ("id", "x", ["a"], 6),
                ("id", "x", ["a", ""], 1)):
        try:
            store.write(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝：{bad}")
    for bad_k in (-1, 1.5, True):
        try:
            store.recall(["主题"], k=bad_k)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"非法 k：{bad_k!r}")

    # 不修改返回值影响内部
    result = store.recall(["主题"], k=1)
    result[0]["text"] = "篡改"
    assert store.recall(["主题"], k=1)[0]["text"] == "用户偏好浅色主题"

    print("验收通过 ✅")
