# 第 2.2 课：流式输出（SSE / 增量拼接 / AbortController）

> 前置：完成 0.2（SSE 基础）、0.4（前后端流式协作）和 2.1（Chat Completions）
> 本课形式：解释 → 本地示例 → 可选 API 实验 → 测验
> 阶段位置：阶段 2「LLM API 应用开发」第二课

## 本课目标

1. 理解 `stream=True` 时响应从完整 message 变为多个 delta chunk。
2. 能按 SSE 事件边界而非网络读取边界解析数据。
3. 能安全拼接 `delta.content`，处理空 delta、`[DONE]` 和 finish reason。
4. 能用 `fetch` + `ReadableStream` 实现打字机效果。
5. 能用 `AbortController` 取消请求，区分用户停止与异常中断。

---

## 一、解释

### 2.1 为什么要流式输出

非流式请求需要等模型完成整段回答；流式请求在生成过程中持续传回增量：

```text
非流式：请求 ───────────────────────→ 完整回答
流式：  请求 ─→ “RAG” ─→ “ 会检索” ─→ “资料” ─→ 完成
```

流式主要改善首字延迟和可感知等待时间，不一定减少总生成时间或 token 成本。用户也能更早点击停止。

### 2.2 `message` 与 `delta`

非流式通常读取：

```python
data["choices"][0]["message"]["content"]
```

流式 chunk 只带本次增量：

```json
{"choices": [{"delta": {"content": "RAG"}, "finish_reason": null}]}
```

每次都追加而非覆盖：

```python
text += chunk["choices"][0]["delta"].get("content", "")
```

开始 chunk 可能只带 `role`，也可能有空 delta、推理增量或工具参数增量；空 `content` 不应报错。工具调用在 2.3 学习。

### 2.3 SSE：按事件边界解析

OpenAI 兼容接口常见形式：

```text
data: {"choices":[{"delta":{"content":"你"}}]}

data: {"choices":[{"delta":{"content":"好"}}]}

data: [DONE]

```

网络的 `reader.read()` / TCP 块与 SSE 事件无关：一次读取可能包含半个事件、多个事件，甚至在 JSON 或 UTF-8 字符中间切开。因此要保留 `buffer`，只在 `\n\n` 出现后解析完整事件。浏览器使用：

```javascript
decoder.decode(value, { stream: true })
```

它会处理跨网络块的多字节字符。`data: [DONE]` 是 OpenAI 兼容接口常用结束哨兵，不是所有 SSE 服务的通用规定，应以供应商文档为准。

### 2.4 浏览器消费 SSE

LLM 流常用 POST，而 `EventSource` 仅支持 GET，因此前端通常使用 `fetch` + `ReadableStream`：

```javascript
async function consumeSSE(response, onDelta) {
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')

    let separator
    while ((separator = buffer.indexOf('\n\n')) !== -1) {
      const event = buffer.slice(0, separator)
      buffer = buffer.slice(separator + 2)
      for (const line of event.split('\n')) {
        if (!line.startsWith('data: ')) continue
        const payload = line.slice(6).trim()
        if (payload === '[DONE]') return
        const chunk = JSON.parse(payload)
        onDelta(chunk.choices?.[0]?.delta?.content ?? '')
      }
    }
  }
}
```

React 更新消息时使用函数式 state 更新，避免闭包读取旧文本：

```javascript
setMessages((previous) => {
  const next = [...previous]
  const last = next.at(-1)
  next[next.length - 1] = { ...last, content: last.content + delta }
  return next
})
```

### 2.5 正常完成、截断与异常中断

| 情况 | 信号 | 处理 |
| --- | --- | --- |
| 正常完成 | `[DONE]`，最终 reason 常为 `stop` | 显示并保存完整回答 |
| token 截断 | 最终 reason 为 `length` | 标记可能不完整；JSON / 代码不可直接使用 |
| 异常中断 | 连接关闭但没收到 `[DONE]`，或解析失败 | 保留部分文本，标记“生成中断”，提供重试 |

浏览器读到 `done=true` 不一定是自然完成；必须结合 `[DONE]` 和最终 chunk 判断。

### 2.6 AbortController 停止生成

每次发送创建 controller，把 `signal` 传给 `fetch`：

```javascript
const controller = new AbortController()
try {
  const response = await fetch('/v1/chat', {
    method: 'POST',
    signal: controller.signal,
    body: JSON.stringify({ messages, stream: true }),
  })
  await consumeSSE(response, onDelta)
} catch (error) {
  if (error.name === 'AbortError') {
    setStatus('已停止生成')
  } else {
    setStatus(`请求失败：${error.message}`)
  }
}
```

停止按钮调用 `controller.abort()`。在 React 中用 `useRef` 保存 controller，使发送函数和停止按钮操作同一个对象。

停止只取消浏览器到后端的连接；后端是否继续等待或调用上游，取决于它是否传播断连信号。第 2.6 会学习超时、取消和资源释放。

### 2.7 常见问题

- 每次网络读取直接 `JSON.parse`：遇到半个 JSON 或多个事件会失败。
- 未保留 buffer：会丢 chunk 或漏 `[DONE]`。
- 覆盖而非追加 delta：UI 只显示最后几个字。
- 将 `AbortError` 显示为通用失败：用户主动停止却看到错误。
- 未收到 `[DONE]` 却保存为完整回答：网络中断会被误判。
- 每个 delta 都写数据库：通常应在完成、停止或节流后保存。

---

## 二、示例

### 示例 1：本地 SSE 分帧与增量拼接

脚本故意把 SSE 数据从任意位置切开，模拟真实网络分块；解析器仍能按事件边界拼出完整回答：

```bash
python3 lessons/2.2-流式输出/examples/sse_assembler_demo.py
```

### 示例 2：DeepSeek 流式调用（可选）

`deepseek_stream_complete.py` 使用 `httpx.stream` 请求 DeepSeek，并输出 content delta、最终文本和是否收到 `[DONE]`。运行会产生少量 API 消耗：

```bash
source .venv/bin/activate
python3 lessons/2.2-流式输出/examples/deepseek_stream_complete.py
```

它沿用项目根目录 `.env` 的 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`。

### 示例 3：前端打字机与停止按钮

可复习 [0.4 练习前端](../0.4-前端AI后端协作/exercise/frontend/src/App.jsx)：其中的 `consumeSSE` 负责分帧，`AbortController` 负责停止。建议读完本课后自行重写一次。

---

## 三、测验

### 选择题（说明理由）

1. 为什么不能把每次 `reader.read()` 的结果直接 `JSON.parse`？A 流式返回的JSON串可能不完整，直接 parse 可能报错
   A. 网络块与 SSE / JSON 边界不保证对齐
   B. JSON 只能在服务端解析
   C. 流式没有 JSON
   D. 因为 temperature 太高

2. 下面哪个字段应追加到已显示文本？ B
   A. `choices[0].message.content`
   B. `choices[0].delta.content`
   C. `usage.total_tokens`
   D. `finish_reason`

3. 用户点击停止后，浏览器中最可能捕获到什么错误名称？ B
   A. `SyntaxError`
   B. `AbortError`
   C. `DoneError`
   D. `TokenError`

4. 网络连接关闭但没有收到 `[DONE]` 时，最稳妥的处理是？ C 可视为回答中断，可显示已接受部分并提供重试
   A. 视为完整结果
   B. 删除所有已显示文字
   C. 保留部分文字并标记生成中断，提供重试
   D. 自动把 finish reason 改成 stop

### 简答题

1. SSE 事件边界、网络读取边界和 JSON 对象边界之间是什么关系？
2. 为什么要使用 `TextDecoder.decode(value, { stream: true })`？
3. `AbortController.abort()` 停止了什么？为什么后端仍需要处理断连与上游取消？
4. 对 `finish_reason="length"` 的流式 JSON 输出，为什么不能直接解析入库？应如何处理？

### 编程题

完成 [stream_parser.py](exercise/stream_parser.py) 的三个 TODO：

1. 实现 `drain_sse_events(buffer, incoming)`：从任意网络块拼出完整 SSE `data` payload，保留不完整尾部。
2. 实现 `consume_completion_stream(chunks)`：解析 OpenAI 兼容 chunks，拼接 delta content，识别 `[DONE]` 与最终 finish reason。
3. 实现 `ensure_stream_complete(result)`：缺少 `[DONE]` 或最终原因为 `length` 时拒绝作为完整结果使用。

运行：

```bash
python3 lessons/2.2-流式输出/exercise/stream_parser.py
```

验收标准：

- 网络块在任意位置切开时，仍能恢复所有完整 SSE 事件。
- 能忽略非 `data:` 行，正确识别 `[DONE]`，并按顺序拼接 content delta。
- 无内容 delta 不报错；无效 JSON、错误 choices / delta 结构会抛 `ValueError`。
- `[DONE]` 前断连与 `finish_reason="length"` 都不能通过完整性校验。
- 能解释首字延迟、正常完成、用户停止与异常中断的区别。

### 观察记录

用 2.1 的可选 API 示例和本课流式示例问同一个问题，记录首字出现时间、总完成时间与用户体验差异。
