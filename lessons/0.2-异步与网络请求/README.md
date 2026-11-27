# 第 0.2 课：异步与网络请求（SSE 流式）

> 前置：完成 0.1（Python 基础）
> 本课形式：解释 → 示例 → 测验

## 本课目标

1. 理解同步 vs 异步，以及为什么 AI 应用**必须**异步。
2. 理解 SSE 协议三要素：`data:` 前缀、`\n\n` 分隔、`[DONE]` 结束。
3. 会用 `httpx` 发起流式请求并逐行解析（同步 + 异步两种写法）。
4. 能看懂真实 OpenAI / Anthropic 流式接口的相似结构。

---

## 一、解释

### 1.1 为什么 AI 应用必须异步

大模型生成文字是按 token（词元）逐个生成的：一个字几十毫秒，完整回答几秒到几十秒。这意味着：

- **同步阻塞**：调用 API 的进程傻等，期间什么都干不了。服务器如果是同步的，一个用户在等回复，其他所有用户的请求全部排队。
- **异步**：发请求后立刻回来，等数据到达时再处理（回调 / await）。等待期间 CPU 可以去处理其他请求。

前端你已经很熟：`fetch` 是异步的，浏览器不会因为等接口结果而卡死。Python 的 `asyncio` 是同一套思想，只是语法略有不同。

### 1.2 同步 vs 异步对照（JS → Python）

| JavaScript | Python |
| --- | --- |
| `async function f() {}` | `async def f():` |
| `await fetch(...)` | `await client.post(...)` |
| `await response.text()` | `await response.aread()` |
| `Promise.all([a(), b()])` | `await asyncio.gather(a(), b())` |
| 事件循环（自动） | `asyncio.run(main())` 手动启动 |
| `try/catch` | `try/except` |

注意：Python 里 `await` 只能在 `async def` 里用，并且入口要手动 `asyncio.run(main())`，JS 则自动跑事件循环。

### 1.3 SSE 协议（本课核心）

SSE = Server-Sent Events（服务器推送事件）。普通 HTTP 响应是一次性把完整 body 返回；SSE 则是：

- HTTP 200，`Content-Type: text/event-stream`
- 连接保持打开，服务器**持续**推送事件
- 每个事件：`data: 内容` + 空行（`\n\n`）结束
- 约定用 `data: [DONE]` 表示推送结束

一个真实的 OpenAI 流式响应长这样（`chat.completion.chunk` 格式）：

```
data: {"id":"chatcmpl-1","object":"chat.completion.chunk","choices":[{"delta":{"content":"你"}}]}

data: {"id":"chatcmpl-1","object":"chat.completion.chunk","choices":[{"delta":{"content":"好"}}]}

data: [DONE]
```

要点：

- **为什么 LLM 用 SSE 而不是 WebSocket**：SSE 是单向的（服务器 → 客户端），而 LLM 场景客户端只发一次请求，服务器持续推字，正好匹配；而且 SSE 基于普通 HTTP，有自动重连，实现简单。WebSocket 是双向全双工，适合聊天室、协作编辑这类双方都要实时发的场景。
- **前端怎么消费**：OpenAI 类接口是 POST，所以不能直接用 `EventSource`（它只支持 GET）；前端用 `fetch` + `ReadableStream` 读流，0.4 课会亲手实现打字机 UI。
- Anthropic 的 Claude 流式结构不同（用 `content_block_delta`），但**传输层同样是 SSE**——学会了协议，换哪家模型都只是换 JSON 结构。

### 1.4 httpx 基础

`httpx` 是现代 Python HTTP 客户端（`requests` 的升级版），同步异步都支持，OpenAI / Anthropic 官方 SDK 底层也用它。

- `httpx.post()`：等完整响应回来，返回 JSON —— 适合非流式。
- `httpx.stream("POST", ...)`：连接建立后立刻返回，逐行读 —— **流式必须用它**，否则"首字延迟 = 全部延迟"。
- 同步逐行读：`response.iter_lines()`；异步：`response.aiter_lines()`。

---

## 二、示例：本地 mock LLM + 两个客户端

真实 API 需要密钥，所以这课先用**纯标准库写的 mock 服务端**，模拟 OpenAI 形状的流式接口：每 0.5 秒推一个词。协议和真实接口完全一致，跑通后你换上真实 API 只是换个 URL 和请求体。

文件：

- [mock_sse_server.py](examples/mock_sse_server.py)：本地流式服务端（端口 8000）
- [sse_client.py](examples/sse_client.py)：同步客户端
- [sse_client_async.py](examples/sse_client_async.py)：异步客户端

运行：

```bash
# 项目根目录，先激活虚拟环境
source .venv/bin/activate

# 终端 1：启动服务端
python lessons/0.2-异步与网络请求/examples/mock_sse_server.py

# 终端 2：跑同步客户端
python lessons/0.2-异步与网络请求/examples/sse_client.py

# 再跑异步客户端
python lessons/0.2-异步与网络请求/examples/sse_client_async.py
```

预期看到逐字输出（每 0.5 秒一个字）：

```
HTTP 200
你好！我是通过SSE流式输出的助手。
[流结束]
```

### 客户端关键代码逐行讲解

```python
with httpx.stream("POST", url, json=body, timeout=30) as response:
```

`httpx.stream` 建立连接后**不等完整响应**，立刻进入循环读行。

```python
for line in response.iter_lines():
    if not line.startswith("data: "):
        continue
    data = line[len("data: "):]
```

SSE 的每一行以 `data: ` 开头，去掉前缀就是 JSON 字符串。空行被 `iter_lines` 忽略，所以不用手动处理 `\n\n`。

```python
if data == "[DONE]":
    print("\n[流结束]")
    break
chunk = json.loads(data)
delta = chunk["choices"][0]["delta"].get("content", "")
print(delta, end="", flush=True)
```

`[DONE]` 是结束哨兵；普通行 `json.loads` 解析后取 `choices[0].delta.content`。`end=""` 让每个字连续打印，`flush=True` 强制立即刷到终端（否则会缓冲到一行结束才显示，流式效果就没了）。

### 异步版差别

```python
async with httpx.AsyncClient() as client:
    async with client.stream("POST", url, json=body, timeout=30) as response:
        async for line in response.aiter_lines():
```

只差三处：`AsyncClient`、`client.stream` 前加 `async with`、`iter_lines` 变 `aiter_lines`。入口 `asyncio.run(main())` 启动事件循环。

---

## 三、测验

### 选择题（说明理由）

1. SSE 中每个事件以什么分隔？A. 换行 `\n`　B. 空行 `\n\n`　C. 分号 `;`　D. 逗号 `,`
2. 为什么流式接口不能用普通的 `httpx.post()` 一次拿完整 JSON？
3. Python 的 `await asyncio.gather(a(), b())` 对应 JS 的哪个写法？
4. 服务端推完所有数据后，用哪个标记通知客户端结束？`[DONE]` / `</s>` / `END` / `null`
5. 关于 SSE 和 WebSocket，哪个说法正确？SSE 双向、WebSocket 单向；SSE 单向（服务器→客户端）而 WebSocket 双向；两者完全相同。

### 编程题

**题 1**：在 [sse_client.py](exercise/sse_client.py) 中，把完整回复拼接成一个字符串，最后打印"完整回复：xxx（共 N 个 chunk）"。

**题 2**：完成 [mock_sse_server.py](exercise/mock_sse_server.py) —— 解析请求体里的 `messages`，取最后一条 `role == "user"` 的消息内容，把流式回复改成 `你说的是：{content}`（按每 2 个字一个 chunk 推）。提示：在 `reply_chunks` 中用 `json.loads(raw_body)` 解析请求体。

**题 3（选做）**：完成 [sse_client_async.py](exercise/sse_client_async.py)，用 `asyncio.gather` 同时请求两个不同问题，观察两个流交错到达。

验收标准：能自己启动服务端 + 客户端看到逐字输出；能说出 SSE 三要素；能解释为什么流式必须用 `httpx.stream`。

