def chunk(text, size, overlap):
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("无效窗口配置")
    for start in range(0, len(text), size - overlap):
        end = min(len(text), start + size)
        yield start, end, text[start:end]
        if end == len(text):
            break


if __name__ == "__main__":
    text = "退款申请需在购买后三十天内提交。退款原路返回。"
    for overlap in (0, 4):
        print("重叠", overlap)
        for start, end, content in chunk(text, 12, overlap):
            print(f"[{start:02d}, {end:02d})", " " * start + content)
