# 第 2.1 课：Chat Completions 完整用法（请求、响应、参数与错误）

> 前置：完成阶段 1（1.1 ～ 1.6）和 0.3（LLM API 接入）
> 本课形式：解释 → 本地示例 → 可选 API 实验 → 测验
> 阶段位置：阶段 2「LLM API 应用开发」第一课

## 本课目标

1. 能构造一份完整的非流式 Chat Completions 请求。
2. 理解 `model`、`messages`、`temperature`、`max_tokens`、`response_format`、`stream` 的职责。
3. 能从响应中安全读取 `content`、`finish_reason` 和 `usage`。
4. 知道 `finish_reason="length"` 代表输出可能被截断。
5. 能区分网络 / HTTP / 响应结构错误，并为调用方提供明确异常。

本课只学习非流式调用；2.2 会专门处理 SSE 流式增量和中断，2.3 会学习工具调用。

---

## 一、解释

### 2.1 一次调用的全貌

Chat Completions 是典型的 HTTP 请求—响应：

```text
应用构造 messages 和参数
  → POST /chat/completions
  → 服务端推理
  → choices + usage + finish_reason
  → 应用解析、校验、展示或继续处理
```

调用成功不表示“答案正确”。HTTP 200 只说明服务端成功返回；你的程序仍需要处理内容为空、输出被截断、JSON 格式不符合预期等业务情况。

### 2.2 请求体：最小请求与常用参数

OpenAI 兼容接口的基本请求形状：

```python
body = {
    "model": "deepseek-chat",
    "messages": [
        {"role": "system", "content": "你是一个简洁的助手。"},
        {"role": "user", "content": "用一句话解释什么是 RAG。"},
    ],
    "temperature": 0.3,
    "max_tokens": 120,
    "stream": False,
}
```

| 字段 | 用途 | 常见注意点 |
| --- | --- | --- |
| `model` | 指定模型 | 不同模型价格、能力、上下文和参数支持不同 |
| `messages` | 有顺序的对话上下文 | 需包含 system、历史 user / assistant 与当前 user |
| `temperature` | 控制采样随机性 | 不解决事实可靠性问题；见 1.2 |
| `max_tokens` | 最大生成预算 | 不是保证长度；太小会得到 `length` 截断 |
| `stream` | 是否返回流式增量 | 本课固定为 `False`；2.2 再学习 `True` |
| `response_format` | JSON mode / schema 等输出约束 | 供应商和模型支持不同；见 1.5 |

不要传入 API 未支持的参数，也不要把 API key 放进请求体。密钥只应放在服务端环境变量中，通过 `Authorization: Bearer ...` 请求头发送。

### 2.3 `max_tokens` 与 `finish_reason`

非流式响应的关键片段：

```json
{
  "choices": [
    {
      "message": {"role": "assistant", "content": "RAG 会先检索资料，再让模型基于资料回答。"},
      "finish_reason": "stop"
    }
  ],
  "usage": {"prompt_tokens": 30, "completion_tokens": 18, "total_tokens": 48}
}
```

常见 `finish_reason`：

| 值 | 通常表示 | 应用处理 |
| --- | --- | --- |
| `stop` | 模型自然结束，或命中 stop | 可正常显示，但仍要做业务校验 |
| `length` | 用完 `max_tokens` 预算 | 提示输出可能不完整；不要当作完整 JSON 或完整结论直接使用 |
| `tool_calls` | 模型要调用工具 | 交给 2.3 的工具调用循环处理 |

实际供应商返回值可能有额外取值或略有差异；记录未知值，按当前接口文档处理，不要强行假设只会有三种。

### 2.4 `usage`：成本、监控和调试的基础

`usage` 常见字段：

```json
{"prompt_tokens": 30, "completion_tokens": 18, "total_tokens": 48}
```

- `prompt_tokens`：system、历史、当前用户输入和工具结果等输入消耗。
- `completion_tokens`：模型本次生成消耗。
- `total_tokens`：两者之和（不同供应商可能增加缓存等统计字段）。

应该把 usage 与模型名、请求 ID、耗时一起写入可观测日志，但不要把用户敏感内容或 API key 写进日志。第 2.5、6.2 会深入成本和可观测性。

### 2.5 响应解析：先检查形状，再取内容

不要直接假定 `data["choices"][0]["message"]["content"]` 永远存在。至少要检查：

1. `choices` 是否为非空列表。
2. 第一项是否是对象，是否有 `message` 对象。
3. `content` 是否为字符串且非空。
4. `finish_reason` 是否为 `length`，决定是否允许继续使用结果。

例如：

```python
answer = extract_completion(data)
if answer["finish_reason"] == "length":
    raise ValueError("模型输出因 token 上限被截断")
```

如果接口支持 reasoning 字段，它通常是供应商特有扩展；展示与存储时要区分它和给用户看的最终 `content`。不要把“有 reasoning”当成回答一定正确的证据。

### 2.6 错误分层与有限重试

调用过程的失败通常分三层：

| 层级 | 例子 | 处理建议 |
| --- | --- | --- |
| 网络错误 | 超时、DNS、连接中断 | 对幂等读取类请求做有限退避重试 |
| HTTP 错误 | 401 密钥无效、429 限流、5xx 上游故障 | 读取状态码；4xx 多数应修请求，429/5xx 可有限重试 |
| 业务错误 | 200 但 choices 为空、输出被截断、JSON 校验失败 | 不盲目重试；修正参数、返回兜底或转人工 |

“有限”很重要：例如最多 2～3 次，记录错误原因、请求 ID、模型、耗时和 usage。可能产生写入或扣款的操作必须有幂等键和业务确认，不能因为网络超时就随意重放。

### 2.7 一次非流式调用模板

```python
def call_chat(body: dict, api_key: str) -> dict:
    with httpx.Client(timeout=60) as client:
        response = client.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=body,
        )
        response.raise_for_status()
    return response.json()


data = call_chat(body, api_key)
result = extract_completion(data)
print(result["content"])
print(result["usage"])
```

这里的 `extract_completion` 是应用边界：上游响应结构有问题时，应在这里转换为你自己的明确错误，而不是让界面因 `KeyError` 崩溃。

---

## 二、示例

### 示例 1：本地查看请求与响应解析

下面示例不调用 API。它会打印一份请求体，并分别解析正常响应与 `length` 截断响应：

```bash
python3 lessons/2.1-Chat-Completions完整用法/examples/request_response_demo.py
```

### 示例 2：DeepSeek 非流式完整调用（可选）

`deepseek_chat_complete.py` 会使用项目根目录 `.env` 里的 DeepSeek 配置发起一次非流式请求，并打印回答、finish reason 与 usage。

```dotenv
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

运行会产生少量 API 消耗：

```bash
source .venv/bin/activate
python3 lessons/2.1-Chat-Completions完整用法/examples/deepseek_chat_complete.py
```

可以只改一个参数后重跑，例如把 `max_tokens` 改为 `20`，观察 `finish_reason` 和回答是否被截断；不要同时改 model、messages、temperature 和 token 预算。

---

## 三、测验

### 选择题（说明理由）

1. 收到 HTTP 200 是否表示模型回答一定正确、完整？ B HTTP 200 只是 HTTP 响应成功，不代表回答内容的完整和准确
   A. 是，200 代表一切成功
   B. 否，还要检查响应形状、finish_reason 和业务规则
   C. 是，只要 temperature=0
   D. 是，只要有 usage

2. `finish_reason="length"` 最应该触发什么处理？C 此时答案被截断，并不完整，不可直接按照正常完整回答来处理
   A. 直接把结果写入数据库
   B. 认为模型自然结束
   C. 标记输出可能不完整，避免直接用于完整性敏感任务
   D. 把 temperature 调高

3. 用户说“模型上一次已经答过了，为什么还要把历史带上？”最准确的回答是？B 大模型没有记忆，每次问答都是独立的，必须携带历史才能理解上下文
   A. 模型会永久记忆每个 HTTP 请求
   B. Chat Completions 每次请求独立，历史需由应用重新传入
   C. usage 会自动包含所有历史
   D. 只在 stream=True 时需要历史

4. 对 429 限流或短暂 5xx，以下做法更合理的是？B 此时虽然接口返回失败，但不代表参数或者提示词有错误，可以写入日志后有限退避重试
   A. 无限立即重试
   B. 记录错误后有限退避重试
   C. 忽略错误，按成功继续解析
   D. 把 API key 打到日志里排查

### 简答题

1. 写出一次非流式请求至少需要的 `model`、`messages`、`stream`，并说明 `temperature` 和 `max_tokens` 分别控制什么。
`model`是制定大模型使用哪个具体的模型版本，`messages`是包含对话和 system 的历史上下文，`stream`是告诉模型api是否使用流式返回
`temperature`控制模型在思考时输出的稳定性，值越低越稳定，值越高越发散，`max_tokens`控制模型输出的最大长度，避免回答内容过长，超出的部分会被截断
2. `finish_reason`、`usage` 与 `content` 各有什么作用？为什么三者都要读取？
`finish_reason`是返回模型回答结束的原因，正常结束/超出长度被截断/需要插入工具调用
`usage`是返回本轮问答中的token消耗情况，可以用于计算模型支出
`content`是模型返回的真正回答内容部分
三者分工不同，各自有各自的作用，所以都要读取
3. 为什么不能在前端直接调用带有 API key 的模型接口？请写出一种更安全的架构。
1）会泄漏模型 API key，导致 token 被盗用
2）前端跟后端分工不同，历史会话拼接、权限验证等适合放在后端处理
安全的架构：前端负责显示对话历史和提交用户输入内容，后端负责读取 api key，拼接 prompt 并调用模型 api，然后返回前端
4. 设计 429 限流的处理策略：重试次数、等待方式、日志字段和用户兜底文案。
例如最多重试 3 次、指数退避加随机抖动、记录状态码/请求 ID/模型/耗时、最终提示“服务繁忙，请稍后重试”。

### 编程题

完成 [chat_contract.py](exercise/chat_contract.py) 的三个 TODO：

1. 实现 `build_chat_body`：构造并校验非流式请求体。
2. 实现 `extract_completion`：从响应对象安全提取 content、finish_reason 和 usage。
3. 实现 `ensure_complete`：当 finish_reason 为 `length` 时拒绝使用可能被截断的内容。

运行：

```bash
python3 lessons/2.1-Chat-Completions完整用法/exercise/chat_contract.py
```

验收标准：

- 请求体包含 `model`、复制后的 `messages`、`temperature`、`max_tokens`、`stream=False`。
- 空白 model、空 messages、非法 role、空 content、错误参数类型或越界参数会抛 `ValueError`。
- 解析器拒绝缺失 / 空 `choices`、空 content、错误 `usage` 类型和错误字段类型。
- `ensure_complete` 拒绝 `finish_reason="length"`，通过 `stop` 与未知但非空的完成原因。
- 能解释 HTTP 成功、模型完成与业务成功之间的区别。

### 观察记录

任选一次真实 API 调用，记录 model、temperature、max_tokens、finish_reason 与 usage；再写下如果回答被 `length` 截断，产品界面应该怎样提示用户。
本题忽略