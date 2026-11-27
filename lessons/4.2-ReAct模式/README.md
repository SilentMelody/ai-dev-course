# 第 4.2 课：ReAct 模式（真实模型驱动）

> 前置知识：4.1、2.3（Function Calling）
> 本课有两套示例：**离线事件模型**（`demo.py`）和 **真实模型循环**（`react_agent.py`）

## 本课目标

1. 说清 ReAct 的"思考—行动—观察"循环，以及它和"一次工具调用"的区别。
2. 知道现代实现为什么用**原生 tool calling** 而不是解析 `Thought/Action` 文本。
3. 能处理**并行工具调用**：一次模型回复里有多条 `tool_call`，逐条执行、逐条回填。
4. 能把**内部推理**（`reasoning_content`）和**可审计轨迹**（trace）分开，不混进同一个字段。
5. 能在工具报错时让循环继续（错误码 + 可重试标记 + 回填），而不是整个崩掉。

---

## 一、解释

### 1.1 ReAct 是什么，不是什么

ReAct = Reasoning + Acting。核心不是"让模型输出一段思考文本"，而是：

> **下一步做什么，取决于上一步看到了什么。**

下面这个任务用一次工具调用做不完：

```text
问：第一周和第二周的借阅量相差多少？
第 1 步：查 week1 → 12
第 2 步：查 week2 → 15      ← 第 2 步的参数（week2）不依赖第 1 步结果，可以并行
第 3 步：difference(15, 12) → 3   ← 这一步的参数来自前两步的观察
第 4 步：用观察到的数字作答
```

如果第 3 步之前你就把 `difference(15, 12)` 写死在代码里，那叫**工作流**，不叫 Agent。
区别只有一个：**参数是运行时从观察里来的，还是写代码时就知道的。**

### 1.2 两种实现：文本解析 vs 原生 tool calling

早期 ReAct 靠提示词让模型输出固定格式，再正则解析：

```text
Thought: 我需要先查第一周
Action: week_records
Action Input: {"week": "week1"}
Observation: 12
```

问题很直接：模型少写一个冒号、把 JSON 写成 Markdown 代码块、加一句"好的，我来查询"，你的正则就挂了。**你花在解析容错上的时间，比写业务还多。**

现在主流做法是把工具 schema 交给 API（2.3 学的 `tools` 参数），由模型返回结构化的 `tool_calls`：

```python
message["tool_calls"] = [
    {"id": "call_00_...", "type": "function",
     "function": {"name": "week_records", "arguments": "{\"week\": \"week1\"}"}},
]
```

你只需要处理 `arguments` 这**一个**字符串——而且它仍然可能是非法 JSON，仍然要校验（4.3 专门讲）。

> 本课仍保留一点"文本 ReAct"的痕迹：模型的 `reasoning_content` 字段就是它的思考过程。
> 但它**只用于调试和展示"为什么这么决策"，绝不能当作程序输入**。

### 1.3 一轮循环里到底发生了什么

真实的一次迭代有五件事，顺序不能乱：

```text
1. 带着完整历史调用模型（history 里要有上一轮的 assistant.tool_calls 和 tool 结果）
2. 模型返回 message
   ├─ 有 tool_calls → 继续第 3 步
   └─ 没有 tool_calls → 这是最终回答，结束
3. 把这条 assistant 消息**原样**放回历史（tool_calls 的 id 必须保留）
4. 逐条执行 tool_calls，把结果作为 role="tool" 的消息放回历史，tool_call_id 对应上
5. 回到第 1 步
```

第 3 步是最容易漏的：很多人只把 `content` 放回历史，丢掉了 `tool_calls`。
下一轮模型发现"我说过要调用工具，但历史里没有这个调用"，就会重复调用，或者干脆编一个结果。

### 1.4 并行工具调用

一次回复里可以有多条 `tool_call`（本课示例里模型就并行查了 week1 和 week2）：

```json
{"role": "assistant", "tool_calls": [
  {"id": "call_00", "function": {"name": "week_records", "arguments": "{\"week\":\"week1\"}"}},
  {"id": "call_01", "function": {"name": "week_records", "arguments": "{\"week\":\"week2\"}"}}
]}
```

契约是：**每一条都必须有一条 `role="tool"` 的消息回填，且 `tool_call_id` 一一对应。**
少回一条，下一轮请求在多数供应商那里会直接 400。

并行带来两个真实问题：

- **顺序**：工具之间可能有依赖（先查订单、再退款）。模型并行发出时你要么按 id 串行执行，要么先校验依赖。
- **副作用**：并行执行两个写操作（两个 `create_ticket`）可能互相冲突。读操作可以并行，写操作要幂等键（4.3）。

### 1.5 轨迹：审计事件 vs 内部推理

这是本课最容易被做错的一点。看下面两条信息：

| | 内部推理 `reasoning_content` | 审计事件 trace |
| --- | --- | --- |
| 来源 | 模型生成 | 你的代码记录 |
| 内容 | "用户问两周差值，我应该先查 week1…" | `{"step":1,"tool":"week_records","args":{"week":"week1"},"status":"ok"}` |
| 用途 | 调试"模型为什么这么想" | 前端渲染、审计、计费、复盘 |
| 能否当程序输入 | **不能**（自由文本，随时变） | 能（结构稳定，有 schema） |
| 能否给用户看 | 一般不建议（可能含敏感推测） | 建议（这就是"过程透明"） |

所以事件里只放白名单字段：`step / type / tool / args / status / observation`。
**不要**把模型的整段推理塞进事件，也不要把 tool 的完整返回值（可能几十 KB）塞进去——存摘要 + 引用。

### 1.6 工具报错是常态

真实 Agent 里，工具失败率远高于你的预期：参数类型不对、ID 不存在、上游超时、权限不足。
正确做法不是 `try: ... except: pass`，而是把错误**结构化地回填给模型**：

```python
{"ok": false, "error": "unknown_week", "message": "没有 week3 的数据，可用值：week1、week2",
 "retryable": false}
```

模型看到这个，通常会改参数或改口说"资料不足"。跑一遍：

```bash
python3 lessons/4.2-ReAct模式/examples/react_agent.py "第三周比第一周多多少？"
```

你会看到它没有编数字，而是明确说"第三周数据不可用"。这就是错误码设计的价值：
**给模型可执行的反馈，而不是给它一段 Python traceback。**

### 1.7 什么时候停

三种结束状态，缺一不可：

| 状态 | 触发 | 返回什么 |
| --- | --- | --- |
| `answered` | 模型给出最终回答 | 回答 + 完整 trace |
| `limit` | 达到最大步数 / 预算 | **不给答案**，只给已验证的观察 + 状态 |
| `insufficient` | 关键证据缺失 | 说明缺什么，请用户补充 |

`limit` 时最忌讳"让模型凑一个答案"。宁可返回"我没查完"，也不要返回一个看起来合理但没依据的数字——
这就是阶段 6 评估里"拒答率"指标的来源。

### 1.8 前端怎么消费轨迹（你的主场）

轨迹是给界面用的，设计要点：

- 每个事件有稳定的 `step_id`，**同一步的调用和结果复用同一个 id**，前端才能做"先显示转圈、再替换成结果"。
- 事件是追加流（append-only），前端用 `useReducer` 按 id 合并，不要整段重渲染。
- 状态机只有四个值：`running / ok / error / limit`。不要给每个工具发明一套状态。
- 工具结果里的长文本默认折叠，只展示摘要 + "查看原始结果"。

阶段 7 的轨迹面板会直接复用这里的结构。

### 1.9 常见坑

- 只回填 `content`，丢掉 `tool_calls` → 模型重复调用。
- 并行调用只回填一部分 → 下一轮 400。
- 把 `reasoning_content` 当最终答案展示 → 用户看到"我应该先查询…"。
- 解析 `arguments` 不校验 → `{"week": 3}`、`{"week": null}` 直接进业务函数。
- 工具异常直接抛出循环 → 一次上游超时让整轮对话失败。应该回填错误让模型改口。
- 没有步数上限 → 模型在两个工具之间来回横跳，账单翻倍（4.4 专门练）。

---

## 二、示例

两个示例分工不同，**先离线再在线**：

### 示例 1：离线事件模型（不花钱）

```bash
python3 lessons/4.2-ReAct模式/examples/demo.py
```

用固定脚本产生轨迹，`week2` 缺失时直接返回 `insufficient`。它的价值是：
**先在没有模型干扰的情况下，把"事件长什么样"定下来**，之后真实模型的输出也要能塞进同一个结构。

### 示例 2：真实模型循环（约 2~4 次调用）

```bash
source .venv/bin/activate
python3 lessons/4.2-ReAct模式/examples/react_agent.py
python3 lessons/4.2-ReAct模式/examples/react_agent.py "第三周比第一周多多少？"
python3 lessons/4.2-ReAct模式/examples/react_agent.py --show-reasoning
```

观察三件事：

1. 第 1 步模型**并行**发了两个 `week_records`（一条 assistant 消息，两条 tool_call）。
2. 第 2 步的 `difference` 参数来自前两步的观察，不是写死的。
3. 换成"第三周"的问题，工具返回 `unknown_week`，模型改口说资料不足——**没有编数字**。

把 `--show-reasoning` 加上，对比"内部推理"和"审计轨迹"的差别：前者是自然语言，后者是结构化事件。

---

## 三、测验

### 选择题（说明理由）

1. 一次模型回复里有 2 条 `tool_call`，你只回填了 1 条 `role="tool"` 消息，最可能发生什么？
   A. 模型自动补全另一条
   B. 下一轮请求报错，或模型重复调用
   C. 没有任何影响
   D. 工具会被自动重试

2. 下列哪一项**不应该**进入审计事件？
   A. `tool` 名称
   B. `args`
   C. 模型的 `reasoning_content` 全文
   D. `status`

3. 工具返回 `{"ok": false, "error": "invalid_argument", "retryable": true}`，最合理的下一步是？
   A. 终止整个会话
   B. 把错误原样回填给模型，让它修正参数
   C. 忽略错误，继续用上一次结果
   D. 直接把错误信息展示给最终用户

4. 达到 `max_steps` 时，正确的返回是？
   A. 让模型基于已有观察"总结一个答案"
   B. 返回 `limit` 状态 + 已验证的观察，不给结论
   C. 无限重试直到成功
   D. 抛异常

### 简答题

1. "工作流"和"Agent 循环"的分界线是什么？举一个只能循环、不能工作流的例子。
2. 为什么必须把 assistant 的 `tool_calls` 原样放回历史？漏掉会怎样？
3. `reasoning_content` 和 trace 各自服务谁？为什么不能合并成一个字段？
4. 工具错误码里为什么要带 `retryable`？模型拿到它和不拿到它，行为有什么区别？
5. 前端渲染轨迹时，为什么同一步的调用和结果要复用 `step_id`？

### 编程题

完成 [practice.py](exercise/practice.py) 的三个 TODO，实现一个**可单元测试的** Agent 循环：

1. `validate_decision`：把模型给的决策校验成可信对象（类型、工具名、参数键、参数值、枚举）。
2. `append_event`：生成字段白名单内的审计事件，step 单调递增，全程深拷贝。
3. `run_loop`：跑循环、执行工具、错误回填、预算耗尽降级。

```bash
python3 lessons/4.2-ReAct模式/exercise/practice.py
```

验收标准：

- 非法决策（未知工具、错参数、空回答、多余字段、非字典）全部抛 `ValueError`。
- 工具抛异常时循环不崩，错误变成 `status="error"` 的观察，模型还能继续。
- `max_steps` 用尽返回 `status="limit"` 且 `answer is None`。
- 事件只保留白名单字段（`reasoning` 之类的额外字段被丢弃）。
- 修改返回的事件不会影响传入的 `trace / decision / observation`。
- 把 `ScriptedModel` 换成真实 HTTP 调用，循环逻辑一行不用改——这是本练习的设计目标。

### 观察记录

用 `react_agent.py` 跑三个问题，记录：模型各发了几次调用、有没有并行、遇到错误后是改参数还是改口。
把三次的 trace 存成 JSON，作为阶段 4 验收项目的「轨迹可视化」素材。
