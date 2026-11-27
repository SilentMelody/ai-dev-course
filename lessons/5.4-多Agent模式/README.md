# 第 5.4 课：多 Agent 模式（路由、监督者、交接契约）

> 前置知识：4.1、5.2、5.3
> 真实模型示例：[supervisor.py](examples/supervisor.py)

## 本课目标

1. 分清路由（router）、监督者（supervisor）、协作对话三种结构，知道各自适用场景。
2. 让 supervisor 输出**结构化决策**，而不是"我觉得应该…"的自由文本。
3. 定义节点之间的**交接契约**（handoff），让每一步都可校验、可重放、可追踪。
4. 把"完成条件"写在代码里，而不是交给模型判断。
5. 知道哪些节点该用模型、哪些该用确定性代码——多 Agent 不等于处处用模型。

---

## 一、解释

### 1.1 三种结构，别混着用

| 结构 | 谁决定下一步 | 适合 | 风险 |
| --- | --- | --- | --- |
| 路由 router | 一次分类 | 意图明确、专家固定（客服分流） | 分类错就全错 |
| 监督者 supervisor | 每轮看状态决定 | 步骤不定、需要动态分工 | 循环、成本高 |
| 协作对话 | 多个角色互相评审 | 写作、评审、对抗性检查 | 互相确认同一个错误 |

本课做的是 supervisor：它不产出内容，只产出**调度决策**。

### 1.2 supervisor 的输出必须是结构化的

自由文本的 supervisor 没法用：

```text
我觉得现在应该让研究员再查一下，因为……
```

你没法校验、没法重放、没法统计。改成 JSON：

```json
{"next": "researcher", "reason": "facts=0，没有依据不能写作"}
```

三个好处：

- `next` 可以校验（必须在允许的节点集合里）；
- `reason` 可以进 trace，出问题时能解释"为什么走了这一步"；
- 决策和执行分离，方便做离线回放和单元测试。

用 `response_format={"type":"json_object"}` 拿 JSON（1.5 学过），但**仍然要校验**——
模型可能返回 `{"next":"research"}` 这种拼写错误。

### 1.3 交接契约：节点之间传什么

不要让节点之间传"整段聊天记录"。传一个明确的产物对象：

```json
{
  "from": "researcher",
  "to": "writer",
  "artifact": {"facts": [...], "sources": ["refund"]},
  "status": "ok"
}
```

字段固定的好处：

- **可校验**：`status="ok"` 时 `sources` 不能为空；
- **可合并**：多个 researcher 的结果按 `sources` 去重合并；
- **可审计**：前端能画出"谁交给了谁、带了什么"；
- **可恢复**：断点续跑只需要存这个对象，不用重放对话。

### 1.4 完成条件写在代码里

模型最容易犯的错是"过早宣布完成"：

```json
{"next": "finish", "reason": "已经回答了"}
```

但此时 `draft` 是空的，或者草稿里没有任何引用。所以 `finish` 前必须有代码检查：

```python
if not state["draft"]:            → 打回 writer
if not state["sources"]:          → 打回 researcher
if 草稿里没有 [来源ID] 标注:        → 打回 writer
```

本课示例的 `validate_decision` 就是干这个的。注意它返回的是**修正后的决策**，
不是抛异常——打回比崩溃更适合生产环境（但要记录 `forced: true` 以便统计）。

### 1.5 不是每个节点都要用模型

示例里的分工值得记住：

| 节点 | 实现 | 理由 |
| --- | --- | --- |
| researcher | 确定性检索 | 检索结果要可复现、可评估；用模型改写查询是 3.6 的事 |
| writer | 模型 | 需要组织语言、遵守引用格式 |
| supervisor | 模型 | 需要根据状态做判断 |

判断口径：**这一步的输出需要"理解"还是只需要"计算"？** 需要理解才用模型。
把确定性步骤交给模型，你会同时失去可复现性和钱。

### 1.6 防抖：别让 supervisor 原地打转

两个真实故障：

- supervisor 连续两次选同一个节点 → 说明状态没变化，继续选也没用；
- 两个节点互相"谦让"（researcher 说没查到，writer 说没资料）→ 无限循环。

对策：

- `max_rounds` 硬上限（和 4.4 的预算同源）；
- 连续相同决策 → 强制结束或换节点；
- 状态里记录 `notes`，supervisor 能看到"上一步做了什么"，减少盲目重试。

### 1.7 成本与延迟

多 Agent 的成本是**节点数 × 每轮上下文**。三个务实建议：

- supervisor 的输入只放**状态摘要**（facts 数量、草稿前 120 字），不要放全文；
- 能并行的节点并行（两个 researcher 查不同主题），串行只用于有依赖的步骤；
- 给每个节点单独设 `max_tokens`，别让 writer 写 2000 字。

### 1.8 常见坑

- supervisor 输出自由文本 → 无法校验，无法回放。
- 用聊天记录当交接物 → 上下文越滚越大，且无法判断"产物是否完整"。
- `finish` 由模型说了算 → 空答案、无引用答案直接发给用户。
- 所有节点都用模型 → 成本翻倍，且检索结果不可复现。
- 没有 `max_rounds` → 两个节点互相踢皮球。
- 交接记录里塞模型原始推理 → 审计日志膨胀且含敏感推测。

---

## 二、示例

### 示例 1：离线多 Agent 骨架（不花钱）

```bash
python3 lessons/5.4-多Agent模式/examples/demo.py
```

改专家函数让它返回"缺少来源"的产物，观察 supervisor 的决策变化。

### 示例 2：真实 supervisor 路由（约 3 次调用）

```bash
source .venv/bin/activate
python3 lessons/5.4-多Agent模式/examples/supervisor.py
python3 lessons/5.4-多Agent模式/examples/supervisor.py "退款多久到账？可以开发票吗？"
```

观察：

1. 第 1 轮 supervisor 看到 `facts=0`，只能选 researcher；
2. 第 2 轮看到"有来源但没草稿"，选 writer；
3. 第 3 轮检查到"草稿 + 引用齐全"，才允许 finish；
4. 答复里每个结论都带 `[来源ID]`，来源来自检索，不是模型编的。

把问题换成知识库里没有的内容（比如"会员积分怎么算"），会看到 supervisor
在 researcher 和 writer 之间来回，最后被 `max_rounds` 或重复检测拦下，
返回 `blocked` 而不是硬编一个答案。

---

## 三、测验

### 选择题

1. supervisor 的输出应该是？
   A. 一段解释性文字
   B. 结构化决策（next + reason）
   C. 最终答案
   D. 工具调用列表

2. `finish` 的判定权应该属于？
   A. 模型
   B. 代码（检查 draft、sources、引用）
   C. 用户
   D. 随机

3. 节点之间最合适的交接物是？
   A. 完整聊天记录
   B. 结构化产物（facts / sources / draft）
   C. 模型的 reasoning_content
   D. 数据库连接

4. 下列哪个节点最不该用模型？
   A. 起草答复
   B. 在固定文档里按关键词检索
   C. 判断下一步找谁
   D. 把事实改写成客户语气

### 简答题

1. 路由和 supervisor 的区别是什么？各举一个适用场景。
2. 为什么"完成条件"不能交给模型判断？举一个它会过早结束的例子。
3. 交接契约里为什么要带 `sources`？没有它，哪一类错误无法被发现？
4. 多 Agent 的成本为什么可能比单 Agent 高一个数量级？给两个降低成本的措施。

### 编程题

完成 [practice.py](exercise/practice.py) 的三个 TODO：

1. `build_handoff`：构造并校验交接记录。
2. `apply_handoff`：把交接产物合并进状态（来源去重、草稿覆盖、状态推进）。
3. `finalize`：按完成条件给出 answered / blocked，不允许无来源的答案。

```bash
python3 lessons/5.4-多Agent模式/exercise/practice.py
```

验收标准：

- 非法 `from/to`、空 `artifact`、`status="ok"` 却没有 `sources`，都抛 `ValueError`。
- 合并后 `sources` 去重且保持首次出现顺序。
- 没有草稿或没有来源时 `finalize` 必须 `blocked`，且 `answer is None`。
- 草稿里缺引用标注也要 `blocked`。
- 全程不修改传入的 state 与 handoff。

### 观察记录

用 `supervisor.py` 跑两个问题（一个有资料、一个没有），记录：

| 问题 | 轮数 | 每轮 next | 最终状态 | 是否给出答案 |
| --- | --- | --- | --- | --- |

对比两次的 `history`，说明"没有资料时，系统是怎么避免编答案的"。
