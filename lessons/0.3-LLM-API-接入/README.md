# 第 0.3 课：LLM API 接入（DeepSeek）

> 前置：完成 0.2（异步与 SSE）
> 本课形式：解释 → 示例 → 测验

## 本课目标

1. 理解 OpenAI 兼容协议，掌握 DeepSeek 的 base_url 与模型名。
2. 掌握 API key 的安全管理（.env + .gitignore，绝不进代码）。
3. 能用**直连 httpx** 和 **openai SDK** 两种方式发起对话（非流式 + 流式）。
4. 读懂响应结构：`choices[0].message.content` 与 `usage`。

---

## 一、解释

### 1.1 OpenAI 兼容协议

DeepSeek 的接口和 OpenAI **几乎完全一样**，只需改两处：

| 项目 | OpenAI | DeepSeek |
| --- | --- | --- |
| base_url | `https://api.openai.com/v1` | `https://api.deepseek.com` |
| 模型名 | `gpt-4o` / `gpt-4o-mini` | `deepseek-chat`（日常）/ `deepseek-reasoner`（推理）。**以控制台当前可用模型为准**，写进 `DEEPSEEK_MODEL` 环境变量，示例不硬编码 |
| 鉴权 | `Authorization: Bearer <key>` | 完全相同 |
| 请求体 | `model` + `messages` + 参数 | 完全相同 |

所以"兼容协议"的意思是：**你的调用代码可以不改逻辑、只改 base_url 和模型名，就能切换供应商**。这是行业事实标准，学会一家等于学会全部。

### 1.2 密钥管理（安全第一）

- API key 就是钱：按 token 计费，泄露=被盗刷。
- 三原则：**不放代码里、不提交 git、不在聊天里发**。
- 标准做法：项目根目录建 `.env` 文件（已被 .gitignore 忽略），代码用 `python-dotenv` 读取：

```python
from dotenv import load_dotenv
load_dotenv()  # 读取项目根目录的 .env
key = os.environ["DEEPSEEK_API_KEY"]  # 取不到会直接抛错，防止悄悄用空 key
```

### 1.3 请求与响应结构

请求体：

```json
{
  "model": "deepseek-chat",
  "messages": [
    {"role": "system", "content": "系统指令"},
    {"role": "user", "content": "用户消息"}
  ],
  "temperature": 0.7,
  "max_tokens": 200,
  "stream": false
}
```

非流式响应（关键字段）：

```json
{
  "choices": [
    {"message": {"role": "assistant", "content": "回答内容"}}
  ],
  "usage": {
    "prompt_tokens": 20,
    "completion_tokens": 50,
    "total_tokens": 70
  }
}
```

要点：

- `choices` 是数组（可请求多个候选），一般只取 `choices[0].message.content`。
- `usage` 记录本次调用花了多少 token —— 计费和成本监控都靠它。
- 流式时消息变成了增量：`choices[0].delta.content`，和 0.2 课解析的完全一致。

### 1.4 两种调用方式

| 方式 | 优点 | 何时用 |
| --- | --- | --- |
| httpx 直连 | 零依赖、完全可控、锻炼协议理解 | 教学、轻量脚本、调试 |
| openai SDK | 代码少、类型提示全、官方维护 | 生产项目、后续课程主力 |

两种方式发的是**同一个 HTTP 请求**，SDK 只是帮你封装了鉴权、序列化、流式解析。

> ⚠️ 排错时最容易走的两条歪路：
> 1. 遇到证书错误就加 `httpx.Client(verify=False)` 或 `verify=False`。这等于关掉 TLS 校验，中间人可以拿走你的 key。正确做法是升级 `certifi` / 配置企业根证书 / 用系统信任库（本仓库 `truststore` 已装）。
> 2. 把 `base_url`、`model` 硬编码进代码。换供应商时就会漏改一处。全部走环境变量。

---

## 二、示例

先配置密钥：

```bash
# 项目根目录
cp .env.example .env   # 如果还没有 .env
# 编辑 .env，把 DEEPSEEK_API_KEY 换成你的真实密钥
```

（本课示例中 `.env` 已创建，直接编辑即可。）

三个示例（都从项目根目录运行）：

```bash
source .venv/bin/activate
python lessons/0.3-LLM-API-接入/examples/chat_once.py     # httpx 直连，非流式
python lessons/0.3-LLM-API-接入/examples/chat_stream.py   # httpx 直连，流式
python lessons/0.3-LLM-API-接入/examples/chat_sdk.py      # openai SDK，流式
```

### 关键代码逐行讲解

直连非流式（[chat_once.py](examples/chat_once.py)）：

```python
response = httpx.post(
    f"{BASE_URL}/chat/completions",
    json=body,
    headers={"Authorization": f"Bearer {API_KEY}"},
    timeout=60,
)
response.raise_for_status()  # 非 2xx 抛异常，避免拿到错误页还硬解析
data = response.json()
answer = data["choices"][0]["message"]["content"]
usage = data["usage"]
```

直连流式（[chat_stream.py](examples/chat_stream.py)）：和 0.2 课一模一样的 SSE 解析，只是 URL、请求体、鉴权头变了 —— 这就是 0.2 打底的价值。

SDK 流式（[chat_sdk.py](examples/chat_sdk.py)）：

```python
client = OpenAI(
    api_key=api_key,
    base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
stream = client.chat.completions.create(
    model=os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
    messages=[...],
    stream=True,
)
for chunk in stream:
    delta = chunk.choices[0].delta.content
    if delta:
        print(delta, end="", flush=True)
```

注意 SDK 的 `stream=True` 返回值直接可迭代，内部已经帮你解析好了 SSE —— 省掉你手写的解析代码。

另外：部分模型会在 `message` 里额外返回 `reasoning_content`（思考过程）。它**不是**给用户看的答案，也不该直接拼进 UI。阶段 4 会专门区分"模型的内部推理"与"可审计的事件轨迹"。

---

## 三、测验

### 选择题

1. 把代码从 DeepSeek 换成 OpenAI，最少需要改什么？为什么？
2. API key 应该放在哪里？为什么不能直接写在代码里或提交到 git？
3. 非流式响应里，回答内容在哪个字段？token 消耗在哪个字段？
4. 请求体里哪个字段开启流式？流式响应里的内容字段叫什么（`message.content` 还是 `delta.content`）？
5. `response.raise_for_status()` 的作用是什么？如果不加会发生什么？

### 编程题

**题 1（翻译助手）**：完成 [chat_once.py](exercise/chat_once.py) —— system 消息改成"你是一个中英互译助手，只输出译文，不要解释"，user 消息放一句中文，运行后打印译文和 token 用量。

**题 2（命令行聊天）**：完成 [chat_stream.py](exercise/chat_stream.py) —— 用 `input()` 循环接收用户输入，流式返回回答，输入 `exit` 退出。要求维护 `messages` 历史列表（每轮把 user 和 assistant 消息都追加进去），让模型能记住上下文。

**题 3（选做，对比推理模型）**：完成 [chat_sdk.py](exercise/chat_sdk.py)，用 `deepseek-reasoner` 和 `deepseek-chat` 回答同一个数学题并对比输出差异。观察响应里是否多了 `reasoning_content` 字段（思考过程）。

验收标准：完成的练习脚本都能跑通；能说出 OpenAI 兼容协议的含义；`.env` 里的 key 没有出现在任何代码或 git 提交中。
