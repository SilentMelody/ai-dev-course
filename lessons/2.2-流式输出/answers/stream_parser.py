"""2.2 编程练习：按 SSE 事件边界解析模型流并检查完整性。

运行：
  python3 lessons/2.2-流式输出/answers/stream_parser.py

本练习不调用真实 API，只处理模拟的 SSE 网络块。
"""

from __future__ import annotations

import json
from typing import Any


def drain_sse_events(buffer: str, incoming: str) -> tuple[list[str], str]:
    """任务 题 1：从 buffer 和新的网络块中提取完整 SSE data payload。

要求：
    - buffer、incoming 都必须是字符串，否则抛 ValueError。
    - 合并后将 \r\n 规范化为 \n；以 \n\n 作为完整事件边界。
    - 只收集以 "data: " 开头的行；一个事件有多行 data 时用 \n 连接。
    - 返回 (payloads, remainder)，不完整尾部必须留在 remainder。
    """

    if not isinstance(buffer, str) or not isinstance(incoming, str):
        raise ValueError("SSE 块必须是字符串")
    *events, remainder = (buffer + incoming).replace("\r\n", "\n").split("\n\n")
    payloads = []
    for event in events:
        data = [line[6:] for line in event.split("\n") if line.startswith("data: ")]
        if data:
            payloads.append("\n".join(data))
    return payloads, remainder


def consume_completion_stream(chunks: list[str]) -> dict[str, Any]:
    """任务 题 2：解析 OpenAI 兼容 SSE 网络块。

要求：
    - chunks 必须是字符串列表，否则抛 ValueError。
    - 使用 drain_sse_events；遇到 "[DONE]" 设 saw_done=True 并停止消费。
    - 对 JSON payload，读取 choices[0].delta.content；content 缺失时当作空字符串。
    - 拼接所有 content delta；记录最后一个非 None 的 finish_reason。
    - choices / delta / content / finish_reason 结构或类型不合法时抛 ValueError。
    - 返回 {"content": ..., "finish_reason": ..., "saw_done": ..., "remainder": ...}。
    """

    if not isinstance(chunks, list) or any(not isinstance(chunk, str) for chunk in chunks):
        raise ValueError("chunks 必须是字符串列表")
    parts, remainder, reason = [], "", None
    for chunk in chunks:
        payloads, remainder = drain_sse_events(remainder, chunk)
        for payload in payloads:
            if payload == "[DONE]":
                return {"content": "".join(parts), "finish_reason": reason, "saw_done": True, "remainder": remainder}
            data = json.loads(payload)
            choices = data.get("choices") if isinstance(data, dict) else None
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise ValueError("无效的 choices")
            choice = choices[0]
            delta = choice.get("delta")
            content = delta.get("content", "") if isinstance(delta, dict) else None
            finish = choice.get("finish_reason")
            if not isinstance(content, str) or (finish is not None and (not isinstance(finish, str) or not finish.strip())):
                raise ValueError("无效的 delta 或 finish_reason")
            parts.append(content)
            if finish is not None:
                reason = finish
    return {"content": "".join(parts), "finish_reason": reason, "saw_done": False, "remainder": remainder}


def ensure_stream_complete(result: dict[str, Any]) -> None:
    """任务 题 3：判断结果能否作为完整回答使用。

要求：
    - result 必须恰好有 content、finish_reason、saw_done、remainder 四个字段。
    - content 是字符串；finish_reason 是 None 或非空字符串；saw_done 是 bool；remainder 是字符串。
    - 未收到 [DONE]、remainder 非空或 finish_reason == "length" 时抛 ValueError。
    """

    if not isinstance(result, dict) or result.keys() != {"content", "finish_reason", "saw_done", "remainder"}:
        raise ValueError("结果字段无效")
    reason = result["finish_reason"]
    if (not isinstance(result["content"], str) or not isinstance(result["remainder"], str)
        or type(result["saw_done"]) is not bool
        or (reason is not None and (not isinstance(reason, str) or not reason.strip()))):
        raise ValueError("结果字段类型无效")
    if not result["saw_done"] or result["remainder"] or reason == "length":
        raise ValueError("流未完整结束")


def main() -> None:
    stream = (
        'data: {"choices":[{"delta":{"content":"流式"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{"content":"回答"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    chunks = [stream[:19], stream[19:82], stream[82:133], stream[133:]]

    result = consume_completion_stream(chunks)
    ensure_stream_complete(result)

    print("拼接文本：", result["content"])
    print("finish_reason：", result["finish_reason"])
    print("收到 [DONE]：", result["saw_done"])
    assert result["content"] == "流式回答"
    print("\n验收通过：任意分块下仍能恢复完整回答。")


if __name__ == "__main__":
    main()
