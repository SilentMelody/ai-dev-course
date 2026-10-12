# 第 0.4 课：前端 ↔ AI 后端协作（React + SSE）

> 前置：完成 0.3（LLM API 接入）
> 本课形式：解释 → 示例 → 测验
> 学习者背景：前端开发 —— 这一课是把你的强项接上 AI 后端的第一课

## 本课目标

1. 理解为什么必须有"AI 后端"这一层：API key 绝不能进前端，接口由你自己定义。
2. 掌握接口设计：`POST /v1/chat` 的请求/响应约定（非流式 JSON + 流式 SSE 两套）。
3. 理解 CORS：浏览器为什么拦跨域请求、服务端怎么放行、为什么 curl 不受影响。
4. 会用 `fetch` + `ReadableStream` 在浏览器消费 SSE，做出打字机效果。
5. 会用 React 页面消费 `/v1/chat` 流式接口，并支持"停止生成"。

---

## 一、解释

### 1.1 为什么不能前端直连模型 API

0.3 课里你用 Python 直接调 DeepSeek，key 放在本地 `.env`。但**浏览器里没有秘密**：

- 前端代码是公开的，打包后任何访问页面的人都能从 DevTools 里看到 key；
- key 按 token 计费，泄露 = 被盗刷（0.3 课的重点，在这里是硬约束）；
- 前端直连还意味着：换模型、加缓存、限流、审计日志，都要改前端、重新发版。

所以生产结构一定是：

```
浏览器 (React)  --POST /v1/chat-->  你的后端  --httpx.stream-->  DeepSeek
     公开、无 key                       有 key、藏供应商细节
```

前端只和你自己的后端说话；后端负责藏密钥、转发请求、处理错误，以后加任何东西前端都不用动。

### 1.2 接口设计：POST /v1/chat

"AI 后端"不调用模型原生接口，而是暴露一个**你自己设计的接口**。本课约定（刻意保持 OpenAI 兼容风格，方便以后套用）：

请求：

```json
{
  "messages": [
    {"role": "system", "content": "你是一个简洁的助手"},
    {"role": "user", "content": "你好"}
  ],
  "stream": true,
  "temperature": 0.7,
  "max_tokens": 1024
}
```

非流式响应（`stream: false`）：HTTP 200 + `application/json`，和 0.3 课结构一致：

```json
{
  "choices": [{"message": {"role": "assistant", "content": "回答内容"}}],
  "usage": {"prompt_tokens": 20, "completion_tokens": 50, "total_tokens": 70}
}
```

流式响应（`stream: true`）：HTTP 200 + `text/event-stream`，逐块推送，`[DONE]` 结尾：

```
data: {"choices":[{"delta":{"content":"你"}}]}

data: {"choices":[{"delta":{"content":"好"}}]}

data: [DONE]
```

设计原则：**前端需要什么，接口就暴露什么**。供应商细节（URL、鉴权头、错误页长什么样）全部藏在后端。将来从 DeepSeek 换到别的模型，前端代码一行不改——这正是 0.3 课"兼容协议"思想的工程化落地。

### 1.3 CORS：浏览器专属的关卡

浏览器有**同源策略**：页面（`http://localhost:5173`）请求另一个源（`http://127.0.0.1:8000`），浏览器默认拒绝读取响应。这防的是"你登录了银行，别的网页替你去银行发请求"。

关键认知：

- **只有浏览器在意 CORS**。curl、Python、Node 后端之间互调完全不受限；
- 服务端要显式放行：返回 `Access-Control-Allow-Origin` 等响应头；
- 跨域 POST 且带自定义头时，浏览器会先发一个 `OPTIONS` **预检（preflight）**，服务端必须回 2xx，浏览器才会发真正的 POST；
- 开发期可以 `Access-Control-Allow-Origin: *`（放行所有来源）；生产环境应只放行你自己的域名。

本课后端处理了 `OPTIONS` 和三种响应头，你会看到它长什么样。

### 1.4 浏览器消费 SSE：fetch + ReadableStream

0.2 课学过 SSE 三要素：`data:` 前缀、`\n\n` 分隔、`[DONE]` 结尾。浏览器端有一个坑：

> **`EventSource` 只支持 GET，而 LLM 接口是 POST（要发 messages 历史），所以不能用它。**

正确姿势是 `fetch` + `ReadableStream`：

```js
const response = await fetch('/v1/chat', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ messages, stream: true }),
})

const reader = response.body.getReader()      // 拿到字节流
const decoder = new TextDecoder()

while (true) {
  const { done, value } = await reader.read() // 等下一块字节
  if (done) break
  buffer += decoder.decode(value, { stream: true })
  // 按 \n\n 切事件 → 去 data: 前缀 → 判断 [DONE] → JSON.parse → 取 delta.content
}
```

`fetch` 给你的是**原始字节流**，SSE 的切分、解析要自己写——和 0.2 课 Python 里 `iter_lines()` 做的事一模一样，只是换成了 JS。

配套的还有一个**停止**能力：`AbortController`。

```js
const controller = new AbortController()
fetch('/v1/chat', { signal: controller.signal })
// 用户点"停止"：
controller.abort()   // 浏览器断开连接 → 后端不再收到生成中的请求 → 不再计费
```

`abort()` 会中断读取并抛 `AbortError`，catch 里判断 `err.name` 即可区分"用户主动停"和"真出错了"。

### 1.5 为什么流式必须用 SSE 而不是普通 JSON

（本课重点，也是学习计划里指定的简答题）

- **首字延迟 vs 完整延迟**：普通 JSON 必须等模型把整段回答生成完才能返回；SSE 生成一个字推一个字，用户几百毫秒就能看到开头。
- **体验**：打字机效果让用户感觉"它正在想、正在写"，长回答不焦虑；等完整 JSON 的空白时间会让用户以为挂了。
- **成本感知**：回答可以被用户随时打断（AbortController 断连 = 停止计费）；普通 JSON 拿到时钱已经花完了。
- **连接语义**：SSE 是单向长连接（服务器 → 客户端），LLM 场景客户端只发一次请求，正好匹配；WebSocket 是双向全双工，适合聊天室、协作编辑这类双方持续互动的场景——用不上，还更复杂。
- 技术要点：`Content-Type: text/event-stream` + `data:` 前缀 + 空行分隔 + `[DONE]` 结束，都是普通 HTTP，不需要特殊协议。

---

## 二、示例

目录结构：

```
examples/
├── server.py              Python 后端：/v1/chat SSE 代理 + CORS + 静态托管
└── frontend/              React 前端（Vite）：fetch + ReadableStream 打字机聊天
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── main.jsx
        ├── App.jsx        ← 核心代码：SSE 解析、AbortController、聊天 UI
        └── App.css
```

运行（两个终端，都在项目根目录）：

```bash
# 终端 1：启动后端（读取项目根目录 .env 里的密钥）
source .venv/bin/activate
python lessons/0.4-前端AI后端协作/examples/server.py

# 终端 2：启动前端
cd lessons/0.4-前端AI后端协作/examples/frontend
npm install      # 第一次
npm run dev
```

浏览器打开 `http://localhost:5173`，发消息就能看到逐字输出。

生产模式（选看）：`npm run build` 后，构建产物会生成到 `frontend/dist`，后端 `GET /` 直接托管它——打开 `http://127.0.0.1:8000/` 就是完整应用，演示"前后端一体部署"。

### 后端关键代码

**CORS（三件套 + 预检）**：

```python
def _cors(self):
    self.send_header("Access-Control-Allow-Origin", "*")
    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

def do_OPTIONS(self):
    self.send_response(204)
    self._cors()
    self.end_headers()
```

**流式代理（上游 SSE 原样转发）**：

```python
with httpx.stream("POST", f"{DEEPSEEK_BASE_URL}/chat/completions",
                  json=body, headers=upstream_headers(), timeout=60) as upstream:
    upstream.raise_for_status()          # 上游出错就还没发 200，还能回 JSON 错误
    self.send_response(200)
    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
    self.send_header("Connection", "close")   # 见下面的"两个坑"
    self.end_headers()
    for line in upstream.iter_lines():
        if line.startswith("data: "):
            self.wfile.write((line + "\n\n").encode())  # 补回 SSE 的空行分隔
            self.wfile.flush()
            if line == "data: [DONE]":
                break   # 见下面的"两个坑"
```

注意两点：

- `raise_for_status()` 在发送 200 之前调用——上游 4xx/5xx 时我们还能给前端回一个正常 JSON 错误；先发 200 就来不及了。
- 流式连接会长期占用一个线程，所以用 `ThreadingHTTPServer`（每个连接一个线程），否则一个用户在等回复时，其他所有请求都会排队。

另外这里藏着两个真实的坑，代码里都处理了：

1. **看到 `[DONE]` 必须 break，不能等连接关闭**。DeepSeek 发完 `[DONE]` 后不会关连接（keep-alive），傻等 EOF 会永远等下去。这和 0.2 课客户端的写法完全一致——`[DONE]` 就是流结束的契约。
2. **SSE 没有 `Content-Length`，body 的结束靠"关闭连接"标记**。服务端必须显式 `Connection: close`，否则客户端会以为还有后续数据，一直等到超时。

### 前端关键代码

**SSE 消费**（`consumeSSE`）：`getReader()` 逐块读字节，`TextDecoder` 解码，按 `\n\n` 切事件，去 `data: ` 前缀，`[DONE]` 就结束，否则 `JSON.parse` 后把 `delta.content` 追加到气泡里。

**停止生成**：`AbortController` 用 `useRef` 存起来，fetch 传 `signal`，"停止"按钮调 `controller.abort()`。`finally` 里重置状态。观察后端日志——停止后上游连接立即断开，不再计费。

前端默认连 `http://127.0.0.1:8000/v1/chat`；如果后端换了端口，用环境变量覆盖：`VITE_API_BASE=http://127.0.0.1:8021 npm run dev`（前后端不在同一台机器时同理）。

### 常见问题

1. **8000 端口被占用**：0.2 课的 mock 服务端也默认用 8000。先停掉旧进程（找到终端 Ctrl-C，或 `lsof -iTCP:8000 -sTCP:LISTEN` 看 PID 再 `kill`），再启动本课后端。
2. **`npm install` 报 ETARGET / 找不到版本**：你的 npm 配了内网镜像（`npm config get registry` 能看到），它可能同步不及时。临时切官方源安装即可，不影响全局配置：

   ```bash
   npm install --registry=https://registry.npmjs.org
   ```

3. **后端提示"连不上上游模型服务"**：检查项目根目录 `.env` 里的 `DEEPSEEK_API_KEY` 是否有效、`DEEPSEEK_BASE_URL` 是否正确；本地代理/防火墙也会导致这个错误。

---

## 三、测验

### 选择题（说明理由）

1. 为什么前端不能直接调 DeepSeek API，而必须经过自己的后端？（提示：key、改供应商、加功能）
避免 api key 暴露在浏览器，修改供应商或者模型时，只需要改服务端即可，如果要加一些额外的字段和参数，在自己的后端包装更方便
2. `EventSource` 为什么不能用来消费本课的 `/v1/chat` 流式接口？
`EventSource`只支持get方法的请求，llm 请求一般为 post，因为要包含 messages，长度较大
3. 浏览器跨域 POST 前，什么情况下会先发 `OPTIONS` 预检？服务端需要回什么？
带自定义头时会先发 `OPTIONS` 预检，服务器需要返回预检结果，如 2xx 的状态码表示可以真正发送
4. 流式响应的 `Content-Type` 是什么？结束标记是什么？事件之间靠什么分隔？
流式响应的 `Content-Type` 是`text/event-stream` 结束标记是 [DONE] `\n\n`
5. 前端读流式响应用 `response.json()` 还是 `response.body.getReader()`？"停止生成"用哪个 API 实现？
前端读流式响应用`response.body.getReader()`，"停止生成"用 AbortController.abort()

### 简答题

为什么流式必须用 SSE 而不是普通 JSON？（至少说出 3 点，参考 1.5）

### 编程题

**题 1（后端）**：在 `exercise/server.py` 里把 `temperature` 和 `max_tokens` 从前端请求透传给 DeepSeek。验收：用 README 里的 curl 命令验证 `max_tokens` 生效（回答明显变短）。

**题 2（后端，选做）**：给 `/v1/chat` 加参数校验——`messages` 缺失或为空时返回 400，而不是把空数组发给上游。验收：`curl -d '{"messages":[]}'` 得到 400 + 明确错误信息。

**题 3（前端）**：在 `exercise/frontend/src/App.jsx` 里实现"停止生成"按钮（AbortController 三件套：创建、传 signal、abort）。验收：生成中点"停止"，界面立即停住并提示"已停止生成"，后端日志同步断开连接。

**题 4（前端，选做）**：加一个"流式/非流式"切换。`stream=false` 时后端返回完整 JSON（含 `usage` token 用量），前端一次性渲染。验收：对比两种模式的首字延迟、打字机效果、能否中途停止，并说出你的结论。

验收标准：网页版聊天跑通（打字机输出 + 停止生成）；能解释 CORS 为什么只拦浏览器；能解释为什么流式必须用 SSE；`.env` 里的 key 不出现在任何前端代码里。

---

## 四、阶段 0 小结与验收

这是阶段 0（环境与 Python 准备）的收官课。到此你已经具备：

- Python + venv + httpx（0.1 ~ 0.2）
- 手写 SSE 解析（0.2）
- LLM API 接入与密钥管理（0.3）
- 前后端协作：接口设计、CORS、浏览器流式消费（0.4）

**阶段验收交付**："终端版 + 网页版"最小聊天 demo：

- 终端版：0.3 课 `exercise/chat_stream.py`（多轮记忆 + 流式）
- 网页版：0.4 课示例（React + SSE + 停止生成）

能力自评表（1~5 分，未达 4 分的知识点进入复盘）：

| 能力 | 自评 |
| --- | --- |
| 用 Python 发起 HTTP 请求并解析 JSON | ☐ |
| 手写 SSE 解析（Python + 浏览器两端） | ☐ |
| 调用 OpenAI 兼容协议并管理 API key | ☐ |
| 设计并实现一个流式 `/v1/chat` 接口 | ☐ |
| 解释 CORS 并处理后端放行 | ☐ |
| 用 React + ReadableStream 做打字机聊天 | ☐ |
