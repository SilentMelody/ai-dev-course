"""第 3.2 课练习：三种切分 + 尾部合并。

切分的验收标准不是"能跑"，而是三条硬约束：
  1. 不丢字：原文每个非空白字符都要出现在某一块里
  2. 不超长：每块不超过 max_size（否则会挤爆上下文）
  3. 不产生空块 / 碎片块

完成三个 任务 后运行：
  python3 lessons/3.2-文本切分/answers/practice.py
"""

from __future__ import annotations

import re


# ------------------------------------------------------------------ 任务 1
def split_fixed(text: str, size: int = 100, overlap: int = 20) -> list[str]:
    """固定窗口切分。

    要求：
    - size 必须是正整数；overlap 必须是非负整数且 < size；否则 ValueError。
    - text 为空或全空白 → 返回 []。
    - 每块长度 <= size，块内 strip 后非空才保留。
    - 不丢字：原文中所有非空白字符，按顺序拼起来应等于各块按顺序拼起来
      （忽略块首尾空白与块间重叠）。
    - overlap 的作用是让相邻块共享边界；overlap=0 时块之间不重叠。
    """
    if type(size) is not int or type(overlap) is not int or not 0 <= overlap < size:
        raise ValueError("窗口大小或重叠无效")
    chunks = []
    for start in range(0, len(text), size - overlap):
        block = text[start:start + size].strip()
        if block:
            chunks.append(block)
        if start + size >= len(text):
            break
    return chunks


# ------------------------------------------------------------------ 任务 2
def split_by_headings(text: str) -> list[str]:
    """按 Markdown 标题（^#{1,6}\\s）切分。

    要求：
    - 每个标题连同其正文成为一块，块以标题行开头。
    - 第一个标题之前的内容（前言）如果有非空文本，作为单独一块（不带标题）。
    - 连续标题之间没有正文时，保留标题本身作为一块（不要丢标题）。
    - 没有标题时，整篇去空白后作为一块返回（空文本返回 []）。
    - 返回的每一块都已 strip。
    """
    chunks = []
    current = []
    for line in text.splitlines():
        if re.match(r"^#{1,6}\s", line):
            block = "\n".join(current).strip()
            if block:
                chunks.append(block)
            current = []
        current.append(line)
    block = "\n".join(current).strip()
    if block:
        chunks.append(block)
    return chunks


# ------------------------------------------------------------------ 任务 3
def merge_small(chunks: list[str], min_size: int = 40, max_size: int = 200) -> list[str]:
    """把过短的碎片向后合并，返回新列表，不修改输入。

    要求：
    - 0 < min_size <= max_size，否则 ValueError。
    - 从左到右扫描：若当前块长度 < min_size，且与**下一块**合并后
      长度（含一个换行）<= max_size，则合并，继续看新的下一块。
    - 合并保留顺序，用 "\\n" 连接，并 strip。
    - 最后一块过短且无法与前面合并时，合并进前一块（若合并后 <= max_size）；
      仍不行就保留（宁可短，不要超长）。
    - 不得产生空块。
    """
    if type(min_size) is not int or type(max_size) is not int or not 0 < min_size <= max_size:
        raise ValueError("最小块与最大块设置无效")
    blocks = [block.strip() for block in chunks if block.strip()]
    result = []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        index += 1
        while len(block) < min_size and index < len(blocks) and len(block) + 1 + len(blocks[index]) <= max_size:
            block += "\n" + blocks[index]
            index += 1
        result.append(block)
    if len(result) > 1 and len(result[-1]) < min_size and len(result[-2]) + 1 + len(result[-1]) <= max_size:
        tail = result.pop()
        result[-1] += "\n" + tail
    return result


# ------------------------------------------------------------------ 验收
def chars(text: str) -> str:
    return re.sub(r"\s+", "", text)


if __name__ == "__main__":
    source = "退票退款原路返回。改签收费百分之十。发票在订单页申请。轮椅服务请到柜台办理。婴儿票不占座。"

    # ---------- split_fixed：不丢字、不超长
    def grams(text: str) -> set[str]:
        return {text[i:i + 4] for i in range(len(text) - 3)}

    for size, overlap in ((30, 8), (50, 0), (17, 16)):
        chunks = split_fixed(source, size, overlap)
        assert chunks and all(0 < len(chunk) <= size for chunk in chunks), (size, chunks)
        joined = chars("".join(chunks))
        if overlap == 0:
            assert joined == chars(source), (size, "丢字了")
        else:
            # 有重叠时无法直接拼接比对，用 4-gram 覆盖检查"没有整段丢失"
            assert grams(chars(source)) <= grams(joined), (size, "丢字了")

    assert split_fixed("   ", 10, 2) == []
    for bad in ((0, 0), (10, 10), (10, -1)):
        try:
            split_fixed(source, *bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝 size/overlap={bad}")

    # ---------- split_by_headings
    markdown = """前言：本文说明退改签规则。

# 退票

退款原路返回。

## 改签

起飞前 2 小时可改，收费 10%。

## 发票
"""
    blocks = split_by_headings(markdown)
    assert blocks[0] == "前言：本文说明退改签规则。"
    assert blocks[1].startswith("# 退票")
    assert blocks[2].startswith("## 改签")
    assert blocks[3] == "## 发票", "空正文的标题也要保留标题本身"
    assert all(block == block.strip() and block for block in blocks)
    assert split_by_headings("没有标题的一段话。") == ["没有标题的一段话。"]
    assert split_by_headings("   ") == []

    # ---------- merge_small
    merged = merge_small(["a" * 10, "b" * 10, "c" * 150, "d" * 5], min_size=20, max_size=200)
    assert merged[0] == "a" * 10 + "\n" + "b" * 10, merged
    assert merged[-1].endswith("d" * 5), merged

    tail = merge_small(["x" * 10, "y" * 10], min_size=20, max_size=100)
    assert tail == ["x" * 10 + "\n" + "y" * 10], tail

    no_room = merge_small(["x" * 10, "y" * 150], min_size=20, max_size=100)
    assert no_room == ["x" * 10, "y" * 150], "合并会超长时必须放弃"

    original = ["a" * 10, "b" * 10]
    merge_small(original, min_size=5, max_size=100)
    assert original == ["a" * 10, "b" * 10], "不得修改输入"

    for bad in ((0, 100), (50, 40)):
        try:
            merge_small(["x"], *bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"应当拒绝 min/max={bad}")

    print("验收通过 ✅")
