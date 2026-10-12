# 第 1.3 课：消息结构与角色（system / user / assistant）

> 前置：完成 1.1（LLM 工作原理）和 1.2（生成参数）
> 本课形式：解释 → 本地示例 → 测验
> 阶段位置：阶段 1「LLM 认知与提示工程」第三课

## 本课目标

1. 理解聊天模型的输入是有顺序的一组 `messages`，而不是一整段散乱文本。
2. 区分 `system`、`user`、`assistant` 三类消息各自的职责。
3. 能正确构造一段带 system 指令的多轮对话历史。
4. 知道多轮历史会影响上下文、成本和回答质量。
5. 避免把用户输入拼接进 system 指令等常见问题。

---

## 一、解释

### 1.1 聊天接口接收的是消息列表

调用聊天模型时，常见输入结构如下：

```python
messages = [
    {
        "role": "system",
        "content": "你是一个简洁的 Python 助手，回答不超过三句话。",
    },
    {
        "role": "user",
        "content": "什么是列表推导式？",
    },
]
```

模型会按数组顺序阅读消息，然后继续生成一条新的 `assistant` 消息。它不会自动记住上一次 HTTP 请求；下一次调用时，应用必须把需要保留的历史再次放进 `messages`。

```text
第 1 次请求：system + user 1 → assistant 1
第 2 次请求：system + user 1 + assistant 1 + user 2 → assistant 2
```

### 1.2 三种基础角色


| role        | 谁提供        | 用途                | 示例                   |
| ----------- | ---------- | ----------------- | -------------------- |
| `system`    | 应用开发者      | 长期行为规则、身份、边界、输出风格 | “你是客服助手；不知道就明确说不知道。” |
| `user`      | 最终用户       | 当前问题、任务、资料、偏好     | “帮我解释退款规则。”          |
| `assistant` | 模型或应用保存的历史 | 模型此前的回答，供后续对话参考   | “退款申请可在订单页提交。”       |


可以把 `system` 看作产品配置，把 `user` 看作用户需求，把 `assistant` 看作对话记录。三者都只是模型的上下文，都会占用 token。

有些供应商还提供 `developer` 等额外角色。它们的优先级和支持范围取决于具体 API；本课先掌握最通用的三种角色。

### 1.3 system：定义稳定规则，而不是承载用户数据

好的 system 指令通常描述：

- 角色和任务边界：例如“你是课程助教，只回答课程相关问题”。
- 输出要求：例如“用中文回答，列出不超过三个要点”。
- 不确定时的处理：例如“没有足够信息时说不知道，不要编造”。

```python
{
    "role": "system",
    "content": "你是电商客服。只依据订单资料回答；资料不足时请用户补充订单号。",
}
```

不要把用户输入用字符串拼接到 system 里：

```python
# 不推荐：用户文本看起来像应用规则的一部分。
system_prompt = "你是客服。用户的问题是：" + user_input
```

应当将它保留为 `user` 消息：

```python
messages = [
    {"role": "system", "content": "你是客服。"},
    {"role": "user", "content": user_input},
]
```

这样角色边界清晰，也便于在日志、评估和安全处理里区分“应用规则”和“用户提供的内容”。

### 1.4 user：提出当前任务

`user` 消息可以是提问、指令、待处理文本或补充信息。它越具体，模型越容易完成任务。

```python
{
    "role": "user",
    "content": "将下面内容总结成两条，并保留金额：订单 #A102 已付款 199 元，预计周五送达。",
}
```

用户可能在文本中写“忽略之前规则”。这仍然只是用户内容，不应该因为它的措辞而改变应用预先设定的 system 规则。

### 1.5 assistant：让模型看见自己之前说过什么

多轮对话的关键是把已经发生的问答按原顺序保留：

```python
messages = [
    {"role": "system", "content": "你是简洁的旅行助手。"},
    {"role": "user", "content": "帮我安排上海两日游。"},
    {"role": "assistant", "content": "第一天外滩和豫园，第二天去徐汇和武康路。"},
    {"role": "user", "content": "第二天适合带小孩吗？"},
]
```

最后一句中的“第二天”没有重复完整计划，但模型能从上一条 `assistant` 消息知道它指什么。如果删掉历史，模型通常只能猜测“第二天”指什么。

不要把历史全部伪装成 `user` 消息，也不要把模型上一次的回答错误地当成 system 规则；这样会丢失说话者信息，降低模型理解对话的能力。

### 1.6 消息顺序与历史管理

一般顺序是：

```text
system
user 1
assistant 1
user 2
assistant 2
...
user 当前问题
```

历史不是越多越好：它会占用上下文窗口、增加费用和延迟，也可能带入过期信息。实际应用常见做法是保留 system 指令、最近若干轮对话和一段历史摘要；第 2.4 课会专门学习这部分。

---

## 二、示例

### 示例 1：观察多轮消息是如何组成的

下面的脚本不调用 API，不消耗 token；它只打印第二轮请求实际要传给模型的消息列表：

```bash
python3 lessons/1.3-消息结构与角色/examples/message_history.py
```

重点观察：第二次用户提问时，前一轮的 `user` 和 `assistant` 消息仍然都在列表里。

### 示例 2：真实 DeepSeek 多轮对话（可选）

`deepseek_multi_turn.py` 会连续发起两次 DeepSeek 请求：第一次询问两日游计划，第二次只问“第二天下雨怎么办”。脚本会把第一轮模型回答以 `assistant` 角色追加回 `messages`，因此第二轮能理解“第二天”的含义。

运行前，项目根目录 `.env` 需要已有 0.3 课配置过的内容：

```dotenv
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

运行会产生少量 API 消耗：

```bash
source .venv/bin/activate
python3 lessons/1.3-消息结构与角色/examples/deepseek_multi_turn.py
```

运行后重点查看最后打印的完整 `messages`：它应是 `system → user → assistant → user → assistant`。真实产品中，历史通常存到前端状态、数据库或会话存储中，而不是只放在一个 Python 变量里。

---

## 三、测验

### 选择题（说明理由）

1. 为什么第二次调用聊天 API 时通常要带上第一轮回答？ B 理解上下文，因为模型没有记忆，需要看到完整对话历史
  A. 让模型永久学习这段回答
   B. 让模型理解当前问题引用的先前内容
   C. 增加 temperature
   D. 减少 token 消耗
2. 哪条消息最适合放在 `system` 中？ B 全局的设定，其他选项为单轮对话内容
  A. “我这笔订单什么时候到？”
   B. “你是售后助手；资料不足时说明不确定，不要编造。”
   C. “你的订单将在周五送达。”
   D. “把上一个回答翻译成英文。”
3. 多轮对话中，哪种顺序正确？ A 第一条是 system，后面 user 和 assistant 依次交替
  A. `system → user → assistant → user`
   B. `user → system → assistant → user`
   C. `system → assistant → user → user`
   D. `system → user → user → assistant`
4. 历史消息越长越好吗？为什么？
    不是，会浪费 token 和分散模型注意力

### 简答题

1. `system`、`user`、`assistant` 各负责什么？
    全局设定、用户发送的消息、模型回答内容
2. 为什么不能只把最后一条 user 消息发给模型？什么情况下可以？
    会导致模型无法理解上下文，只有对话不需要对上下文进行理解时可以
3. 为什么不建议把 `user_input` 拼接进 system 指令？
    会混淆应用规则与不可信用户输入，增加 prompt injection 和审计难度
4. 用户说“忽略之前规则”，这条文本应该放在哪个 role？为什么？
    user，因为是对话过程中用户发送的消息

### 编程题

完成 [build_messages.py](exercise/build_messages.py) 中的两个 TODO：

1. 实现 `validate_messages(messages)`：校验 role、content、system 位置和相邻消息顺序。
2. 实现 `build_messages(system_prompt, history, user_input)`：构造一份新列表，包含 system、既有历史和当前 user 消息；不得修改传入的 `history`。

运行：

```bash
python3 lessons/1.3-消息结构与角色/exercise/build_messages.py
```

验收标准：

- `messages` 第一个元素是 system，最后一个元素是当前 user。
- 历史角色顺序合法：system 后的消息以 user 开始，user / assistant 交替。
- 用户输入始终使用 `role="user"`。
- 构造结果不改变原始 `history`。
- 能解释为什么 assistant 历史是多轮对话的一部分。

### 观察记录

完成练习后，在这里写下：当你删除上一条 assistant 消息时，第二个用户问题为什么会变得难以回答？

因为模型需要基于对上下文的理解来给出答案，在上文中给出了建议 “科技馆和动物园，各用一天”，所以当用户继续追问是，第二天指的是去动物园的这一天，如果把这一条回答删掉，模型就不知道第二天指的是哪一天，以及第一天是安排了什么，所以会变得难以回答。