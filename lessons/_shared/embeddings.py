"""阶段 3 起共用的 embedding 工具。

为什么要有这个文件：
- 每个示例各自加载一次模型会很慢（约 2 秒 + 100MB 内存）；
- 模型名、缓存目录、国内镜像需要统一配置。

依赖（ONNX 推理，不需要安装 torch）：
  pip install fastembed

国内网络（下载模型走镜像）：
  export HF_ENDPOINT=https://hf-mirror.com

模型缓存默认放在项目下的 .cache/huggingface，可用 FASTEMBED_CACHE 覆盖。
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = Path(os.environ.get("FASTEMBED_CACHE", ROOT / ".cache" / "huggingface"))
MODEL_NAME = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5")

# bge 系列的中文检索指令：查询要加前缀，文档不加。加错会明显掉点。
QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："

_model = None


def _load():
    global _model
    if _model is not None:
        return _model
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(CACHE_DIR))
    try:
        from fastembed import TextEmbedding
    except ImportError as error:  # pragma: no cover - 环境问题
        raise SystemExit(
            "缺少 fastembed。安装：pip install fastembed\n"
            "国内网络先设置：export HF_ENDPOINT=https://hf-mirror.com"
        ) from error
    _model = TextEmbedding(MODEL_NAME, cache_dir=str(CACHE_DIR))
    return _model


def embed(texts: list[str], *, is_query: bool = False) -> np.ndarray:
    """把一批文本变成归一化向量（shape: [n, dim]）。"""
    if not texts:
        raise ValueError("texts 不能为空")
    prepared = [f"{QUERY_PREFIX}{text}" if is_query else text for text in texts]
    vectors = np.asarray(list(_load().embed(prepared)), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.clip(norms, 1e-12, None)


def cosine(left: np.ndarray, right: np.ndarray) -> float:
    """两个归一化向量的余弦相似度（等于点积）。"""
    return float(np.dot(left, right))


def similarity(query: str, documents: list[str]) -> list[float]:
    """便捷函数：单个查询对一组文档的相似度。"""
    q = embed([query], is_query=True)[0]
    docs = embed(documents)
    return [float(score) for score in docs @ q]


if __name__ == "__main__":
    docs = ["退票成功后，退款原路返回。", "电子发票可在订单页申请。", "办公地点在园区南门。"]
    for question in ("钱什么时候退回来？", "怎么开发票？"):
        scores = similarity(question, docs)
        print(question)
        for score, text in sorted(zip(scores, docs), reverse=True):
            print(f"  {score:.3f} {text}")
    print("模型：", MODEL_NAME, "维度：", embed(["测试"]).shape[1])
