"""本地示例：网络块任意切分时，仍按 SSE 事件拼接模型增量。"""

from __future__ import annotations

import json


def drain_sse_events(buffer: str, incoming: str) -> tuple[list[str], str]:
    buffer = (buffer + incoming).replace("\r\n", "\n")
    events: list[str] = []

    while "\n\n" in buffer:
        raw_event, buffer = buffer.split("\n\n", maxsplit=1)
        data_lines = [line[6:] for line in raw_event.split("\n") if line.startswith("data: ")]
        if data_lines:
            events.append("\n".join(data_lines))
    return events, buffer


def main() -> None:
    stream = (
        'data: {"choices":[{"delta":{"content":"你"},"finish_reason":null}]}\r\n\r\n'
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\r\n\r\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\r\n\r\n'
        "data: [DONE]\r\n\r\n"
    )
    chunks = [stream[:23], stream[23:71], stream[71:118], stream[118:]]

    buffer = ""
    text = ""
    finish_reason = None
    for index, chunk in enumerate(chunks, start=1):
        print(f"\n网络块 {index}：{chunk!r}")
        payloads, buffer = drain_sse_events(buffer, chunk)
        for payload in payloads:
            if payload == "[DONE]":
                print("收到 [DONE]")
                continue
            data = json.loads(payload)
            choice = data["choices"][0]
            delta = choice["delta"].get("content", "")
            text += delta
            finish_reason = choice.get("finish_reason") or finish_reason
            print(f"追加：{delta!r}，当前文本：{text!r}")

    print(f"\n最终文本：{text}")
    print(f"finish_reason：{finish_reason}")
    print(f"未消费 buffer：{buffer!r}")


if __name__ == "__main__":
    main()
