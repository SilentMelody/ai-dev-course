# 第 3.3 课：向量数据库（Chroma 实操）

> 前置知识：3.1、3.2
> 真实示例：[chroma_demo.py](examples/chroma_demo.py)（本地模型 + 本地库，不花钱）

## 本课目标

1. 用真实 Chroma 完成写入、向量查询、元数据过滤、更新、删除。
2. 理解为什么 `where` 过滤不是可选项（租户/权限隔离）。
3. 掌握 `upsert` 的语义：同 id 覆盖、不产生副本。
4. 知道 Chroma / Qdrant / pgvector 的选型差异。

---

## 一、解释

### 1.1 向量库只做四件事

1. 存向量 + 原文 + 元数据
2. 近似最近邻（ANN）查询
3. 元数据过滤（`where`）
4. 增删改查

它**不负责**：切分、嵌入、rerank、评估。这些都在你的应用层，必须自己版本化。

### 1.2 嵌入函数要显式传入

示例里用 `embedding_function=None`，向量由我们自己算好传进去：

```python
vectors = embed([text for _, text, _ in DOCS]).tolist()
collection.add(ids=..., embeddings=vectors, documents=..., metadatas=...)
```

理由：向量库内置的 embedding 函数版本不可控，换库/换模型后你无法确认索引和查询是否一致。
**自己算、自己存版本号**，是可维护的前提。

### 1.3 过滤不是可选项

一次真实运行的输出：

```text
租户 a 的检索结果：
  [refund] 退票成功后，退款原路返回…  距离=0.392
  [invoice] 电子发票可在订单页申请…   距离=0.626

不带过滤时的租户集合：['a', 'b'] ← 这就是为什么 where 不是可选项
```

不传 `where`，B 公司的文档也会被检索出来。多租户系统里这就是数据泄露。
正确做法：**租户/权限条件从认证上下文推导，永远带在查询里**，而不是让模型决定。

### 1.4 upsert 的语义

`upsert` = 有则更新、无则插入。它保证重跑脚本不会产生重复数据：

```python
collection.upsert(ids=["a-refund"], embeddings=..., documents=..., metadatas=...)
assert collection.count() == len(DOCS)   # 条数不变
```

更新时记得改 `version` 元数据 —— 引用溯源需要知道用户看的是哪一版（3.5）。

### 1.5 选型

| 选项 | 适合 | 注意 |
| --- | --- | --- |
| Chroma | 本地开发、原型、单机 | 生产并发/备份能力有限 |
| Qdrant | 自建生产、过滤复杂 | 需要运维；payload 索引要设计 |
| pgvector | 已有 Postgres、要和业务表 join | 索引类型（HNSW/IVFFlat）与召回/速度取舍 |
| 托管服务 | 不想运维 | 成本、数据出域、供应商锁定 |

判断口径：**数据量、过滤复杂度、是否已有 Postgres、团队运维能力**。不是"哪个更先进"。

### 1.6 索引版本化

向量索引和代码一样要版本化：

```text
index_version = hash(model_name + model_version + chunk_strategy + chunk_size)
```

换模型/换切分必须重建，否则查询向量和库里的向量不在同一空间，结果会"看起来能用但什么都不对"。

---

## 二、示例

```bash
source .venv/bin/activate
python3 lessons/3.3-向量数据库/examples/chroma_demo.py
```

脚本会：

1. 建一个持久化到 `.cache/chroma_lesson` 的库（每次运行前清空，保证可复现）；
2. 写入 4 条文档（两个租户）；
3. 带 `where={"tenant": "a"}` 查询；
4. 故意不带过滤再查一次，展示越权；
5. `upsert` 更新一条，验证条数不变；
6. 按 id 和按元数据删除。

---

## 三、测验

### 简答题

1. 为什么不让向量库内置 embedding 函数，而是自己算好再传？
2. 多租户场景下，`where` 条件应该由谁决定？为什么？
3. `upsert` 和 `add` 的区别是什么？重复运行会用哪个？
4. 换 embedding 模型后，旧索引还能用吗？怎么判断该重建？

### 编程题

完成 [practice.py](exercise/practice.py) 的三个 TODO，实现一个最小向量库：

1. `upsert`：幂等写入、维度一致、整批校验、深拷贝。
2. `query`：余弦排序、元数据过滤、阈值、同分按 id。
3. `delete`：按 id 或按元数据，恰好提供一种。

```bash
python3 lessons/3.3-向量数据库/exercise/practice.py
```

验收标准：

- 同 id 重复写入不产生副本，后续修改传入对象不影响库内数据。
- 一批里有一条非法时整批不写入。
- `query` 的 `where` 是精确匹配，`min_score` 是下限，结果同分按 id 升序。
- `delete` 同时给 ids 和 where 时报错；空列表/空字典合法。

### 观察记录

把示例里的 4 条文档换成你项目里的 10 条，记录：带过滤和不带过滤的结果差异、一次查询的距离分布。
