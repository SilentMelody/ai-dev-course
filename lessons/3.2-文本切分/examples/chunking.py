"""第 3.2 课 · 三种切分策略（固定窗口 / 标题 / 句子感知）。

切分的目标不是"切得均匀"，而是"切出来的每一块，单独拿出来仍然能回答一个问题"。
本文件只负责切，效果由 evaluate_chunking.py 用检索命中率来测。

运行：
  python3 lessons/3.2-文本切分/examples/chunking.py
"""

from __future__ import annotations

import re

SAMPLE_DOC = """# 退改签规则

## 退票

旅客在航班起飞前申请退票，退款将按原支付路径返回。信用卡支付通常 3 个工作日内到账，
第三方支付平台可能延迟至 5 个工作日。特价票退票需扣除票面价格的 20% 作为手续费。

## 改签

改签需在航班起飞前 2 小时完成。自愿改签收取票价的 10% 作为手续费，差价多退少补。
因航空公司原因导致的改签，免收手续费，并可申请补偿。

## 发票

电子发票可在订单页申请，1 个工作日内开出。需要增值税专用发票的旅客，请在申请时
填写完整的企业名称、纳税人识别号和开户信息，审核通过后邮寄。

## 特殊旅客

婴儿票不占座，需成人陪同。无成人陪伴儿童需提前 48 小时申请，并支付服务费 200 元。
轮椅服务请在地面服务柜台办理，建议提前 2 小时到达机场。
"""


def split_fixed(text: str, size: int = 180, overlap: int = 30) -> list[str]:
    """固定窗口切分：最简单，也最容易把一句话劈成两半。"""
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("要求 size > 0 且 0 <= overlap < size")
    if not text:
        return []
    step = size - overlap
    chunks = []
    start = 0
    while start < len(text):
        chunk = text[start:start + size].strip()
        if chunk:
            chunks.append(chunk)
        if start + size >= len(text):
            break
        start += step
    return chunks


def split_by_headings(text: str) -> list[str]:
    """按 Markdown 标题切：每块自带标题，语义最完整。"""
    lines = text.splitlines()
    chunks: list[str] = []
    heading = ""
    body: list[str] = []

    def flush() -> None:
        content = "\n".join(body).strip()
        if content:
            chunks.append(f"{heading}\n{content}".strip())

    for line in lines:
        if re.match(r"^#{1,6}\s+", line):
            flush()
            heading = line.strip()
            body = []
        else:
            body.append(line)
    flush()
    return chunks


def split_sentences(text: str, min_size: int = 80, max_size: int = 220) -> list[str]:
    """句子感知：按中文句末标点切，再合并到合适长度。"""
    if not 0 < min_size <= max_size:
        raise ValueError("要求 0 < min_size <= max_size")
    pieces = [piece.strip() for piece in re.split(r"(?<=[。！？!?])", text) if piece.strip()]
    chunks: list[str] = []
    buffer = ""
    for piece in pieces:
        if buffer and len(buffer) + len(piece) > max_size:
            chunks.append(buffer)
            buffer = ""
        buffer += piece
        if len(buffer) >= min_size:
            chunks.append(buffer)
            buffer = ""
    if buffer:
        chunks.append(buffer)
    return chunks


STRATEGIES = {
    "fixed(180/30)": lambda text: split_fixed(text, 180, 30),
    "headings": split_by_headings,
    "sentences(80/220)": lambda text: split_sentences(text, 80, 220),
}


if __name__ == "__main__":
    for name, strategy in STRATEGIES.items():
        chunks = strategy(SAMPLE_DOC)
        average = sum(len(chunk) for chunk in chunks) / len(chunks)
        print(f"\n{'=' * 60}\n{name}: {len(chunks)} 块，平均 {average:.0f} 字")
        for index, chunk in enumerate(chunks[:3], 1):
            preview = chunk.replace("\n", " / ")[:70]
            print(f"  [{index}] {len(chunk)} 字｜{preview}…")
        if len(chunks) > 3:
            print(f"  … 其余 {len(chunks) - 3} 块")
