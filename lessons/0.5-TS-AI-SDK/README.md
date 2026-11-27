# 第 0.5 课：TypeScript AI SDK 支线（Next.js + Vercel AI SDK）

> 前置：0.1 ~ 0.4（尤其是 0.2 的 SSE、0.3 的 API 接入、0.4 的前后端协作）
> 本课形式：解释 → 跑起来 → 观察 → 练习
> 学习者背景：React/TS 前端 —— 这条线把你的强项直接接到 AI 应用上

## 本课目标

1. 用 Next.js App Router 写一个 **Route Handler**，让密钥只存在于服务端。
2. 用 Vercel AI SDK 的 `streamText` + `tool` + zod 实现流式工具调用。
3. 用 `useChat` 渲染 text parts / tool parts，并做一个 running/ok/error 三态工具卡片。
4. 把每一步的 `step / tool / args / status / observation` 作为自定义 data part 推给前端，渲染成轨迹面板。
5. 学会用 `stop()` 中断生成，并分清「用户主动停止」和「真错误」。

---

## 一、为什么前端要学这条线

市场主流 AI 应用栈已经是 **TypeScript 全栈 + Vercel AI SDK**：前端、Route Handler、流式协议、工具定义都在一个仓库、一种语言里。对 React 开发者来说，这不是「再学一门后端」，而是把已有的组件能力、状态管理、交互设计直接用在 AI 产品上。

更重要的是，**前端才是 AI 体验的主场**：

- 流式 UI：首字多快出现、文字怎么渐入、生成中如何不跳动；
- 工具结果渲染：工具返回的不是字符串，而是一张卡片、一个表格、一张图；
- 轨迹时间线：让用户看见「模型查了什么、算错了哪一步」，这属于交互设计，不是 prompt 能解决的。

### 与 Python 课程的关系

同一套概念，换语言实现。你不需要从零理解，只需要做「映射」：

| 概念 | Python 版（0.2 / 4.2 / 6.2） | 本课 TS 版 |
| --- | --- | --- |
| SSE 解析 | `httpx.iter_lines()` 手写拆 `data:` | AI SDK UI Message Stream（底层仍是 SSE） |
| 消息结构 | `list[dict]` | `UIMessage` + `parts` |
| 工具 schema | 手写 JSON Schema | zod `inputSchema`，SDK 自动转 JSON Schema |
| Agent 循环 | `for step in range(max_steps)` | `stopWhen: stepCountIs(5)` |
| 轨迹 trace | 函数返回 `trace: list[dict]` | 自定义 `data-trace` data part |
| 停止生成 | 断开 HTTP 连接 | `useChat().stop()` → AbortController |

### 版本说明

本课实测锁定的组合（见 `web/package.json`）：

- `next@15.5.29`、`react@19.1.10`
- `ai@5.0.294`、`@ai-sdk/react@2.0.297`、`@ai-sdk/openai-compatible@1.0.65`
- `zod@3.25.76`

AI SDK 6/7 已经发布，`useChat`、循环控制、流式响应 API 都发生过变化。**先跑通这套锁定版本**，再按 `node_modules/ai/dist/index.d.ts` 里的实际类型迁移；不要照抄网上旧文章。

本课已在 Node 22 / npm 10 上实测：`npm install`、`npm run build`、`npm run dev` + `curl` 流式请求均通过。

---

## 二、环境准备

要求：Node 22+、npm 10+。不需要 pnpm，也不要创建根目录 `package.json`。

三个变量放在 `web/.env.local`（参考 `.env.local.example`）：

| 变量 | 作用 | 注意 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 服务端调用 DeepSeek | 绝不能带 `NEXT_PUBLIC_` 前缀 |
| `DEEPSEEK_BASE_URL` | 上游地址，默认 `https://api.deepseek.com` | 不要以 `/chat/completions` 结尾 |
| `DEEPSEEK_MODEL` | 模型名，例如 `deepseek-v4-flash` | 以你账号可用的模型为准 |

从仓库根目录的 `.env` 复制（不会把密钥打印到终端）：

```bash
cd lessons/0.5-TS-AI-SDK/web
grep -E '^(DEEPSEEK_API_KEY|DEEPSEEK_BASE_URL|DEEPSEEK_MODEL)=' ../../../.env > .env.local
```

或者手动复制 `.env.local.example` 为 `.env.local` 再填值。`.env.local` 已在 `web/.gitignore` 中，**不要提交**。改完环境变量必须重启 dev server（Next.js 只在启动时加载）。

---

## 三、启动与目录结构

```bash
cd lessons/0.5-TS-AI-SDK/web
npm install          # 第一次
npm run dev          # http://localhost:3000
```

生产模式自检：

```bash
npm run build
npm run start
```

如果 3000 被占用：`npm run dev -- -p 3010`。

```
lessons/0.5-TS-AI-SDK/
├── README.md
└── web/
    ├── package.json            # 依赖与 dev/build/start/typecheck 脚本
    ├── tsconfig.json           # strict，@/* 指向 web/
    ├── next.config.mjs         # outputFileTracingRoot 锁定本目录
    ├── .env.local.example      # 只写变量名与占位符
    ├── .gitignore              # node_modules/.next/.env.local
    ├── app/
    │   ├── layout.tsx          # 根布局与 metadata
    │   ├── globals.css         # 深色双栏样式，无 UI 库
    │   ├── page.tsx            # 客户端：useChat + 工具卡片 + 轨迹面板
    │   └── api/chat/route.ts   # 服务端：密钥、工具、streamText、trace
    └── lib/types.ts            # TraceEvent / ToolObservation / LessonUIMessage
```

---

## 四、关键实现（读代码前先看这四处）

**1）provider：只换 baseURL，不换协议**

```ts
const deepseek = createOpenAICompatible({
  name: "deepseek",
  baseURL: process.env.DEEPSEEK_BASE_URL ?? "https://api.deepseek.com",
  apiKey: process.env.DEEPSEEK_API_KEY ?? "",
});
const model = deepseek(process.env.DEEPSEEK_MODEL ?? "deepseek-chat");
```

DeepSeek 兼容 OpenAI 的 `/chat/completions`，provider 会自己拼后半段，所以 `baseURL` 不要写重复。

**2）工具：schema 与执行函数放在一起**

```ts
week_records: tool({
  description: "查询某一周的图书借阅量。只支持 week1、week2。",
  inputSchema: z.object({ week: z.enum(["week1", "week2"]) }),
  execute: async ({ week }) => ({ week, borrowed: RECORDS[week] }),
}),
```

`inputSchema` 同时负责「发给模型的 JSON Schema」和「execute 参数的 TS 类型」，不需要手写两份。

**3）循环：AI SDK 5 用 `stopWhen`，不是 `maxSteps`**

```ts
streamText({
  model, system: SYSTEM_PROMPT, messages: convertToModelMessages(uiMessages),
  tools, temperature: 0,
  stopWhen: stepCountIs(5),   // 等价于旧版的 maxSteps: 5
  abortSignal: req.signal,    // 用户 stop → 取消上游请求
  onStepFinish: (step) => { /* 写 trace */ },
});
```

**4）trace：为什么不用 response header**

HTTP header 在响应体开始前就发出去了，而 trace 要等工具执行完才产生；等 trace 齐了再发 header，就等于放弃流式。因此 route 里用 `createUIMessageStream`，在 `onStepFinish` 里 `writer.write({ type: "data-trace", data: event })`，前端边收边渲染。每个事件只带白名单字段，和 Python 4.2 的 trace 对齐。

前端从 `message.parts` 里筛 `part.type === "data-trace"`，按到达顺序渲染；工具卡片则直接渲染 `tool-*` parts 的 `input/output/errorText`。

---

## 五、5 个观察点

1. **流式首字**：打开 DevTools → Network → `chat`，看 `text-delta` 什么时候到达。再把 `streamText` 临时改成 `generateText` 对比「等完整答案」的空白时间。
2. **工具调用过程**：问「两周分别多少、相差多少」。正常会出现 step 1 并行查 `week1/week2`，step 2 调 `difference`。看工具卡片从 running → ok，以及右侧 trace 的 `args/observation`。
3. **AbortController 停止**：生成中点「停止」。观察按钮状态、已生成文字是否保留、dev server 是否打印 aborted，以及上游连接是否被取消（停止后不应继续计费）。
4. **错误回显**：把 `.env.local` 的 key 改错或模型名改错再发消息。若是启动前就缺 key，会拿到 500 JSON；若是流开始后上游报错，会以流内 error part 显示。两种路径都要能看懂。
5. **trace JSON 与 Python 版对齐**：对比 `lessons/4.2-ReAct模式/examples/react_agent.py` 的 trace：`step/type/tool/args/status/observation` 一致；`finish` 事件带 `answer`。唯一差异：Python 用 `status:"limit"` 表示预算耗尽，本课收敛为 `type:"limit" + status:"error"`，方便前端只用三态。

---

## 六、常见坑

- **密钥进浏览器**：只要变量名带 `NEXT_PUBLIC_`，Next 就会把它内联进 JS bundle。密钥只能在 Route Handler / Server Component 读；客户端永远只请求 `/api/chat`。
- **Runtime 差异**：本课显式 `export const runtime = "nodejs"`。改成 `edge` 后没有完整 Node API，`maxDuration` 和第三方 SDK 行为也不同；换 runtime 必须重测流式与超时。
- **`useChat` 版本 API 变化**：v4 的 `handleSubmit / input / message.toolInvocations` 在 v5 已换成 `sendMessage({ text }) / parts / tool-* parts`；v6/v7 又有调整。以 `node_modules` 类型为准，本课锁 v5。
- **`maxSteps` 不存在**：AI SDK 5 的 `streamText` 用 `stopWhen: stepCountIs(n)`；写 `maxSteps` 会 TS 报错。
- **baseURL 双 `/v1`**：`https://api.deepseek.com` 和 `https://api.deepseek.com/v1` 都可以，但不要写 `.../v1/chat/completions`，provider 会再拼一次。
- **构建告警**：`@ai-sdk/provider-utils` 会出现 `Critical dependency: the request of a dependency is an expression`，这是上游打包方式导致的已知告警，不影响运行；只要 build 最后是成功即可。
- **npm 报 `EPERM ... _cacache`**：本机 npm 缓存目录权限问题，不是网络问题。用 `npm_config_cache=/tmp/npm-cache npm install` 指定可写缓存即可，不要 sudo 改全局目录。
- **npm 网络失败**：先 `npm install --prefer-offline`，仍失败再换源 `npm install --registry=https://registry.npmjs.org`；不要改仓库根目录的配置。

---

## 七、练习（3 个 TODO）

示例里已有可用实现，练习时请**先读懂、再注释掉、自己写回来**，以行为验收。

**TODO 1：加一个工具。** 新增 `borrow_total`，输入 `{ weeks: ("week1"|"week2")[] }`，返回这些周的借阅总量；同步更新 system prompt 告诉模型何时用它。
验收：问「两周一共借了多少本」时模型会调用它；工具卡片出现新工具；trace 的 `args` 是数组且 `observation.result` 含 `total`；参数为空数组时返回结构化错误而不是崩溃。

**TODO 2：把 trace 渲染成时间线。** 现在是简单竖线列表，升级为按「轮次 + step」分组的时间线：同一步的工具事件归组、finish/limit 有明确终点样式、错误红色、参数和 observation 可折叠。
验收：连续问两轮，两个轮次的事件分组清楚、step 不混在一起；错误事件可一眼定位；新事件到达时面板自动滚到底部；不使用已删除的 `message.toolInvocations`。

**TODO 3：加停止按钮。** 示例已内置 `stop()` 和 `abortSignal`，练习时把这两处注释掉，自己补回。
验收：生成中点停止，1 秒内停止追加文字；已生成内容保留，状态回到可发送；dev server 能看到请求中止；再次发送正常；不能把用户主动停止误报成「请求失败」。

**总验收**：`npm run build` 通过；浏览器里能看到流式文字、工具三态卡片、与服务端一致的轨迹 JSON；停止和错误两条路径都能复现并解释。

---

## 八、下一步

这条线跑通后，可以继续加：工具调用参数流式渲染（`tool-input-delta`）、多轮对话持久化、把 trace 存到数据库做可观测性、以及用同一套 `UIMessage` 接 RAG 工具。回到 Python 主线时，重点对比 6.2 可观测性：事件字段和采样策略是跨语言通用的。
