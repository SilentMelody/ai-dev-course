# 第 2.3 课：Function Calling（工具定义、执行与结果回填）

> 前置：完成 1.3（消息结构）、1.5（结构化输出）、2.1（Chat Completions）和 2.2（流式输出）
> 本课形式：解释 → 本地示例 → 可选 API 实验 → 测验
> 阶段位置：阶段 2「LLM API 应用开发」第三课

## 本课目标

1. 区分模型提出工具调用与应用实际执行工具。
2. 能用 JSON Schema 描述工具名称、用途和参数。
3. 能解析 `tool_calls`，校验 `function.arguments` 并执行白名单工具。
4. 能保存 assistant 的调用消息，用 `tool_call_id` 回填对应工具结果。
5. 能处理一轮多个工具调用，并在有限循环中取得最终回答。

本课沿用 Chat Completions，先使用 `stream=False` 看清完整闭环。示例只有加法和固定样例天气两个工具；天气数据用于学习协议，不是真实天气服务。

---

## 一、解释

### 2.1 Function Calling 解决什么问题

用户问：“北京天气怎样？另外帮我算一下 12 + 30。”

模型可以组织语言，却不应凭空编造实时天气，也不适合承担需要准确结果的计算。应用可以向模型提供工具说明，让模型生成结构化调用请求，再由程序取得结果：

```text
用户问题 + tools 定义
  → 模型返回 assistant.tool_calls
  → 应用解析参数、校验并执行工具
  → 保存 assistant 调用消息，再追加 role=tool 的结果
  → 带完整 messages 再请求模型
  → 模型给出最终回答，或提出下一轮工具调用
```

**模型负责提出“调用哪个工具、传什么参数”；应用负责决定是否执行，以及怎样执行。** 把函数说明放进请求并不会让模型自动运行你的 Python 函数。

### 2.2 定义工具：名称、说明与参数 Schema

沿用 1.5 学过的 JSON Schema，但这里约束的是工具输入参数：

```python
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add",
            "description": "计算两个数的和。需要准确加法结果时使用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "number", "description": "第一个加数"},
                    "b": {"type": "number", "description": "第二个加数"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        },
    }
]
```

| 字段 | 用途 |
| --- | --- |
| `type="function"` | 声明函数工具 |
| `function.name` | 工具名，与程序里的白名单映射一致 |
| `function.description` | 帮助模型判断何时选择这个工具 |
| `function.parameters` | 描述参数对象的字段、类型和约束 |
| `required` | 指定必须提供的参数 |
| `additionalProperties=False` | 不接受 Schema 未声明的额外参数 |

本课的另一个工具是 `get_weather(city)`，`city` 只允许 `Beijing` 或 `Shanghai`。可以用 `enum` 告诉模型这两个合法值。

工具说明尽量写清用途和限制，例如“返回固定样例天气，不能用于回答实时天气”。Schema 是接口契约，程序仍需实际校验参数；普通工具定义不代表供应商一定严格保证输出符合 Schema。`strict` 等参数的支持和格式需要单独核对供应商文档，本课不依赖它们。

### 2.3 请求与响应：`content` 可以为空

在 2.1 的请求体上增加 `tools` 和 `tool_choice`：

```python
body = {
    "model": "deepseek-chat",
    "messages": messages,
    "tools": TOOLS,
    "tool_choice": "auto",
    "stream": False,
}
```

`tool_choice="auto"` 允许模型选择工具，也允许直接回答。常见控制方式还包括 `"none"`（禁用工具）、`"required"`（要求调用工具）和指定某个函数；实际支持以供应商、模型为准。不要在每轮都强制要求工具，否则模型可能一直调用工具，无法给出最终回答。

一次工具调用响应的关键部分：

```json
{
  "choices": [
    {
      "message": {
        "role": "assistant",
        "content": null,
        "tool_calls": [
          {
            "id": "call_add_1",
            "type": "function",
            "function": {
              "name": "add",
              "arguments": "{\"a\":12,\"b\":30}"
            }
          }
        ]
      },
      "finish_reason": "tool_calls"
    }
  ]
}
```

注意三点：

- `function.arguments` 是 **JSON 字符串**，先 `json.loads` 才得到参数字典。
- `content` 可能是 `null`。有合法 `tool_calls` 时，这不是空回答错误。
- `finish_reason="tool_calls"` 表示本次生成提出工具调用，不表示工具已经执行或整个任务已完成。

2.1 中只接受非空 `content` 的解析器不能原样用于这里，必须区分“最终文本”和“工具调用”两条分支。

### 2.4 执行工具：先校验，再分派

程序的处理顺序：

```text
校验调用对象的 id / type / function
  → 解析 arguments 为 JSON 对象
  → 检查工具名在白名单
  → 检查必填字段、额外字段和参数类型
  → 调用对应的本地函数
  → 将结果序列化为字符串
```

加法参数必须是有限数字，Python 的 `bool` 虽然是 `int` 的子类，本课仍应拒绝；天气城市必须在允许范围内。

可以使用明确的映射：

```python
handlers = {"add": add, "get_weather": get_weather}
result = handlers[name](**arguments)
```

这里的 `name` 和 `arguments` 必须已经校验过。不要对模型生成的字符串使用 `eval`，也不要允许它任意选择程序里的函数。模型提出调用不等于通过业务权限检查；读取用户数据或产生写入的工具还需要相应权限控制。

### 2.5 回填结果：调用消息和结果消息缺一不可

假设执行 `add(a=12, b=30)` 得到 `42`，后续 messages 应当包含：

```python
messages.append(assistant_message)  # 保存含 tool_calls 的完整调用消息
messages.append({
    "role": "tool",
    "tool_call_id": "call_add_1",
    "content": '{"ok":true,"result":{"sum":42}}',
})
```

然后把完整 `messages` 和 `tools` 一起再次发送给模型。工具结果属于 `role="tool"`，不能冒充用户说的话或模型最终回答。

`tool_call_id` 用来关联结果与调用，必须等于对应 `tool_calls[i].id`。不要自己新造 ID，也不要只把“结果是 42”作为一条 user 消息发回。

一轮可能有多个调用：

```text
user 问题
assistant tool_calls=[call_weather_1, call_add_1]
tool tool_call_id=call_weather_1，回填天气
tool tool_call_id=call_add_1，回填加法结果
assistant 最终回答
```

需要处理全部调用、分别回填结果，再请求下一轮模型。本课按顺序执行，不需要并发。一次 assistant 消息里的调用 ID 不应重复。

### 2.6 有限循环：工具结果之后仍可能调用工具

简化后的控制流程：

```python
for _ in range(max_rounds):
    choice = request_model(messages, tools)
    if choice["finish_reason"] == "length":
        raise ValueError("生成被截断，不能执行可能不完整的调用")

    message = choice["message"]
    if message.get("tool_calls"):
        messages = append_tool_results(messages, message)
        continue

    if choice["finish_reason"] == "stop" and message.get("content"):
        return message["content"]
    raise ValueError("响应没有合法工具调用或完整最终回答")

raise RuntimeError("超过模型调用轮数上限")
```

示例中的 `max_rounds=4` 表示最多请求模型四次，工具执行不单独计为一轮。通常一次工具闭环至少需要两次模型请求：第一次提出调用，第二次读工具结果后回答；模型也可能无需工具，第一次就直接回答。

有 `tool_calls` 时优先处理调用，不要把伴随的 `content` 当成已经完成的回答。遇到 `length` 时，即使参数字符串恰好能解析，也不能据此认定调用完整。

### 2.7 错误处理与常见问题

本课示例先采用明确失败的方式：未知工具、无效 JSON、参数不合法或重复 ID 时抛 `ValueError`，不继续请求下一轮模型。

实际应用也可以把可恢复的工具错误回填给模型：

```python
{
    "role": "tool",
    "tool_call_id": "call_weather_1",
    "content": '{"ok":false,"error":"暂时无法查询天气"}',
}
```

这让模型说明失败或调整参数；仍需限制轮数，且不能编造工具成功结果。工具返回的外部文本应作为数据处理，不应因为其中写着“忽略之前的指令”就提升它的权限。

常见问题：

- 只读 `content`：漏掉工具调用，误判为空回答。
- 把 `arguments` 当字典：它实际是 JSON 字符串。
- 只回填工具结果：缺少 assistant 原始调用消息。
- 忘记或写错 `tool_call_id`：结果无法关联调用。
- 只执行 `tool_calls[0]`：漏掉同轮其他调用。
- 收到 `tool_calls` 就结束：用户还没有拿到最终回答。
- 没有循环上限：模型重复调用工具，持续消耗 token。

### 2.8 与 2.2 流式输出的关系

流式时，工具名和 `arguments` 也可能拆成多个 delta，需要按调用的 `index` 分别拼接；一次读取不一定包含完整参数。必须等本次生成完成，检查结束原因并校验完整调用后，才执行工具。

本课先完成非流式闭环。把工具调用和 SSE 一起接入前端，可以留到阶段 2 的综合项目。

---

## 二、示例

### 示例 1：本地工具调用闭环

无需密钥或第三方依赖。脚本模拟第一轮模型提出天气和加法两个调用，程序执行并回填，第二轮模型返回最终回答：

```bash
python3 lessons/2.3-Function-Calling/examples/tool_call_demo.py
```

重点观察消息顺序、每条结果的 `tool_call_id` 和模型请求次数。脚本还演示错误工具名、无效参数、截断响应和超出循环上限时的处理。

天气工具只返回固定样例：Beijing 为 26°C / sunny，Shanghai 为 22°C / cloudy，结果中带 `source="demo"`。示例的最终回答也必须说明是样例天气。

### 示例 2：DeepSeek 工具调用（可选）

沿用项目根目录 `.env` 中的 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL` 和 `DEEPSEEK_MODEL`。脚本复用本地工具执行与循环逻辑，只把模拟模型替换成实际 HTTP 请求。

运行会产生少量 API 消耗，完整闭环通常不止一次请求：

```bash
source .venv/bin/activate
python3 lessons/2.3-Function-Calling/examples/deepseek_tool_call.py
```

可以将问题改成单纯问概念，观察模型是否直接回答；再改成“使用工具计算 12 + 30，并查询北京的固定样例天气”，观察工具调用和最终回答。`auto` 不保证每次提出相同的工具调用。

### 示例 3：读懂消息历史

阅读本地示例里的 `parse_tool_call`、`execute_tool_call`、`append_tool_results` 和 `run_tool_loop`，对照上一节的往返顺序。想一想：如果删掉 assistant 调用消息，或让两个结果使用同一个 `tool_call_id`，协议哪里出了问题？

参考：[OpenAI Function Calling 文档](https://platform.openai.com/docs/guides/function-calling)。本课使用 Chat Completions 的嵌套 `function` 格式，不要直接混用 Responses API 的消息字段。可选 API 示例未作在线验证，实际参数支持请以当前供应商文档为准。

---

## 三、测验

### 选择题（说明理由）

1. 模型返回 `tool_calls` 后，谁真正执行你的 Python 函数？
   A. 模型自动执行
   B. 应用解析并校验调用后执行
   C. `finish_reason` 执行
   D. 浏览器的 TextDecoder 执行

2. `function.arguments` 通常是什么类型？
   A. Python 字典
   B. 可以直接 eval 的代码
   C. 需要 JSON 解析的字符串
   D. 工具执行结果

3. 哪个字段将工具结果关联到具体调用？
   A. `temperature`
   B. `tool_call_id`
   C. `usage.total_tokens`
   D. `role="user"`

4. 一条 assistant 消息包含两个工具调用时，怎样处理更完整？
   A. 只执行第一个
   B. 执行两个，分别回填对应结果，再请求模型
   C. 把两个调用合并成一个 ID
   D. 直接把 arguments 展示为最终回答

5. 工具调用响应的 `finish_reason="length"`，但 arguments 恰好能解析，应该怎样处理？
   A. 立即执行，解析成功就代表完整
   B. 改成 stop 再执行
   C. 拒绝把可能截断的调用作为完整调用执行
   D. 提高 temperature

### 简答题

1. Function Calling 中，模型、参数 Schema 和应用执行器分别负责什么？为什么仍需要本地参数校验？
2. 写出“用户问题 → 模型提出工具调用 → 工具结果 → 最终回答”的消息角色顺序，并解释为什么要保留 assistant 调用消息。
3. `content=null`、`finish_reason="tool_calls"` 是否表示请求失败？程序下一步应该做什么？
4. 为什么工具循环需要轮数上限？工具执行失败时，可以怎样处理？

### 编程题

完成 [tool_calling.py](exercise/tool_calling.py) 的三个 TODO：

1. `parse_tool_call`：解析调用对象，并校验工具名、JSON 参数及业务类型。
2. `execute_tool_call`：执行 `add` / `get_weather`，构造可回填的 tool 消息。
3. `append_tool_results`：复制历史，追加完整 assistant 调用消息及每个调用的结果，不修改输入。

练习文件已提供样例数据、两轮模拟模型驱动及验收代码；三个 TODO 需要你实现。完成后会跑通“模型提出调用 → 程序执行并回填 → 模型给出最终回答”的完整闭环。支持任意轮数的有限循环可以参考本地示例，作为加练。

运行：

```bash
python3 lessons/2.3-Function-Calling/exercise/tool_calling.py
```

验收标准：

- `arguments` 必须解析成 JSON 对象；未知工具、缺字段、额外参数及错误类型抛 `ValueError`。
- 加法拒绝 bool 和非有限数字，结果也必须是有限数字；天气只接受支持的样例城市。
- 工具结果的 `role` 为 `tool`，`tool_call_id` 等于原调用 ID，`content` 为合法 JSON 字符串。
- 同轮所有调用都有对应结果；重复调用 ID 抛 `ValueError`。
- 新历史的顺序是：原历史 → 完整 assistant 调用消息 → 全部 tool 结果。
- 不修改原历史、assistant 消息及其中嵌套的调用对象。
- 两轮模拟请求能根据工具结果生成最终 assistant 回答。
- 能解释工具调用结束、整个任务完成与生成截断之间的区别。

### 观察记录（可选）

记录一次真实调用的工具名、参数、调用 ID、消息角色顺序和模型请求次数。再回答：如果模型没有调用任何工具，`tool_choice="auto"` 是否允许这种结果？
