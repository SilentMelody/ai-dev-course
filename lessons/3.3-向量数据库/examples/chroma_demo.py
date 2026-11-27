"""第 3.3 课 · 真实 Chroma + 中文 embedding：写入、过滤、向量查询、更新、删除。

运行（本地模型 + 本地库，不花钱）：
  source .venv/bin/activate
  python3 lessons/3.3-向量数据库/examples/chroma_demo.py

重点看三件事：
  1. 向量由我们自己算好再传进去（embedding_function=None），这样模型与索引版本可控。
  2. 查询必须带租户/权限过滤（where），否则会把别人的数据检索出来。
  3. upsert 是"有则更新、无则插入"，重跑脚本不会产生重复数据。
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import chromadb  # noqa: E402

from _shared.embeddings import embed  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DB_PATH = ROOT / ".cache" / "chroma_lesson"

DOCS = [
    ("a-refund", "退票成功后，退款原路返回，预计 3 个工作日到账。", {"tenant": "a", "kind": "refund"}),
    ("a-invoice", "电子发票可在订单页申请，1 个工作日内开出。", {"tenant": "a", "kind": "invoice"}),
    ("a-pet", "宠物需办理托运手续，不可进入客舱。", {"tenant": "a", "kind": "pet"}),
    ("b-refund", "B 公司的退款政策：7 天内可退。", {"tenant": "b", "kind": "refund"}),
]


def main() -> None:
    shutil.rmtree(DB_PATH, ignore_errors=True)  # 每次从干净库开始，便于复现
    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.create_collection("chunks", embedding_function=None,
                                          metadata={"hnsw:space": "cosine"})

    vectors = embed([text for _, text, _ in DOCS]).tolist()
    collection.add(
        ids=[doc_id for doc_id, _, _ in DOCS],
        embeddings=vectors,
        documents=[text for _, text, _ in DOCS],
        metadatas=[meta for _, _, meta in DOCS],
    )
    print(f"写入 {collection.count()} 条")

    query_vector = embed(["钱什么时候退回来？"], is_query=True).tolist()
    result = collection.query(query_embeddings=query_vector, n_results=2,
                              where={"tenant": "a"}, include=["documents", "metadatas", "distances"])
    print("\n租户 a 的检索结果：")
    for doc, meta, distance in zip(result["documents"][0], result["metadatas"][0],
                                   result["distances"][0]):
        print(f"  [{meta['kind']}] {doc}  距离={distance:.3f}")

    # 越权检查：不传 where 时，B 公司的文档也会出现
    leaked = collection.query(query_embeddings=query_vector, n_results=4, include=["metadatas"])
    tenants = {row["tenant"] for row in leaked["metadatas"][0]}
    print(f"\n不带过滤时的租户集合：{sorted(tenants)} ← 这就是为什么 where 不是可选项")

    # 更新：同 id upsert，不会新增记录
    collection.upsert(
        ids=["a-refund"],
        embeddings=embed(["退票成功后，退款原路返回，预计 5 个工作日到账。"]).tolist(),
        documents=["退票成功后，退款原路返回，预计 5 个工作日到账。"],
        metadatas=[{"tenant": "a", "kind": "refund", "version": 2}],
    )
    assert collection.count() == len(DOCS), "upsert 不应改变条数"
    updated = collection.get(ids=["a-refund"], include=["documents", "metadatas"])
    print(f"\n更新后：{updated['documents'][0]}  version={updated['metadatas'][0]['version']}")

    # 删除：按 id 或按元数据
    collection.delete(ids=["a-pet"])
    collection.delete(where={"tenant": "b"})
    print(f"删除后剩余 {collection.count()} 条：{sorted(collection.get()['ids'])}")

    print("\n要点：向量库只负责'相似度 + 过滤 + 增删改查'，")
    print("      嵌入模型、切分方式、评估集都要你自己版本化（否则索引和查询会悄悄不一致）。")


if __name__ == "__main__":
    main()
