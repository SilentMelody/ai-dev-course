# 第 1.5 课：结构化输出（JSON mode / response_format / schema）

> 前置：完成 1.1 ～ 1.4
> 本课形式：解释 → 本地示例 → 可选 API 实验 → 测验
> 阶段位置：阶段 1「LLM 认知与提示工程」第五课

## 本课目标

1. 知道自然语言格式要求、JSON mode 和 schema 约束的区别。
2. 能为信息抽取任务设计字段、类型、枚举、必填项和边界。
3. 理解 `response_format` 的作用，以及不同供应商支持程度不同。
4. 能在程序侧解析 JSON，并继续校验业务规则。
5. 理解“合法 JSON”不等于“事实正确、安全或可直接执行”。

---

## 一、解释

### 1.1 为什么要结构化输出

模型的自然语言回答适合直接给人看；但当结果需要被代码处理时，稳定的字段结构更重要。

例如要把售后消息路由到不同队列，理想输出不是：

```text
用户似乎想退款，订单号可能是 A102，建议优先处理。
```

而是：

```json
{
  "order_id": "A102",
  "intent": "refund",
  "amount": 199,
  "needs_human": true
}
```

前端可以直接显示 `amount`，后端可以按 `intent` 路由，分析脚本也能统计退款数量。结构化输出解决的是“程序如何稳定消费结果”，不是让模型更懂事实。

### 1.2 三个层级：自然语言、JSON mode、schema

| 方式 | 能保证什么 | 仍然要注意什么 |
| --- | --- | --- |
| 提示词写“请输出 JSON” | 只是模型尽量遵守 | 可能夹带解释、字段缺失或类型不对 |
| JSON mode（常见 `response_format={"type": "json_object"}`） | 输出通常是可解析 JSON 对象 | 不保证字段名、必填项、枚举和业务含义正确 |
| JSON schema / Structured Outputs | 按 schema 限定对象形状和字段类型 | 供应商支持不同；仍要验证业务、权限和事实 |

从上到下约束逐渐增强。即使 API 支持 schema，服务端仍应解析、校验和兜底；不要把模型输出直接拼接进 SQL、支付、删除数据等高风险操作。

### 1.3 先设计数据契约，再写提示词

结构化任务先回答这些问题：

1. 输出对象有哪些字段？
2. 每个字段是什么类型？`string`、`number`、`boolean`、数组还是对象？
3. 哪些字段必填？资料缺失时用 `null`、空数组，还是一个明确枚举？
4. 哪些值只能从固定集合里取？例如 `intent`。
5. 数值范围是什么？例如 `confidence` 必须在 `0 ~ 1`。
6. 是否允许额外字段？通常 API 契约中应设为不允许。

订单抽取的一个数据契约：

```text
order_id: 非空字符串
intent: refund / logistics / product / other
amount: 数字或 null；不能小于 0
needs_human: 布尔值
confidence: 0 到 1 的数字
```

不要为了“看起来完整”强行要求模型填所有资料。无法从资料确定的金额用 `null` 更可靠；这让“不知道”也成为合法的机器可读结果。

### 1.4 JSON mode：先保证可解析形状

OpenAI 兼容接口常见写法：

```python
body = {
    "model": "模型名",
    "messages": [
        {"role": "system", "content": "你只输出一个 JSON 对象。"},
        {"role": "user", "content": "提取订单信息：订单 A102 退款 199 元。"},
    ],
    "response_format": {"type": "json_object"},
}
```

使用 JSON mode 时，提示词里也应明确要求 JSON。拿到结果后仍要：

```python
data = json.loads(content)
validate_order(data)
```

各供应商对字段名、模型支持和限制不同。调用前先看当前模型的文档；如果接口不支持 JSON mode，不要假设传入 `response_format` 一定生效。

### 1.5 JSON schema：把字段规则交给接口

支持 Structured Outputs 的接口通常能接收 JSON Schema。概念示例：

```python
schema = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["refund", "logistics", "product", "other"]},
        "needs_human": {"type": "boolean"},
    },
    "required": ["intent", "needs_human"],
    "additionalProperties": False,
}
```

在支持 strict schema 的 API 中，返回值会受到这些形状约束。注意，JSON Schema 的完整能力和参数格式因供应商而异：有的接口使用 `response_format.json_schema`，有的只支持 JSON object 模式。设计时保留一个程序侧验证器，避免被特定 SDK 锁死。

### 1.6 解析、校验与重试

一条可靠管道通常是：

```text
模型响应文本
  → json.loads：是否为合法 JSON？
  → schema / 类型校验：字段是否齐全、类型和枚举是否正确？
  → 业务校验：金额是否合理、订单是否存在、用户是否有权限？
  → 使用结果 / 请求模型修正 / 人工兜底
```

例如这段 JSON 能解析，却仍不合格：

```json
{"order_id": "A102", "intent": "refund_now", "amount": "199"}
```

问题是 `intent` 不在枚举内、`amount` 是字符串，并且缺少其他必填字段。

当结构校验失败时，可记录原始输出（注意脱敏）、返回明确错误，或进行一次受限重试：把“缺少 `needs_human`、`amount` 必须是数字或 null”作为修正反馈。不要无限重试，避免成本失控与循环。

### 1.7 常见误区

- **只靠 Markdown 代码块**：` ```json ` 不等于机器可解析、字段正确。
- **把所有未知字段写成空字符串**：会混淆“确实为空”和“无法确定”；优先用约定的 `null` 或枚举。
- **将模型输出直接执行**：结构正确也可能是越权指令、错误金额或不存在的订单。
- **schema 设计太宽**：任意字符串、可选字段过多会失去约束价值。
- **schema 设计太死**：现实资料常缺字段；为“不知道”预留 `null` 或 `unknown`。

---

## 二、示例

### 示例 1：本地解析和业务校验

下面脚本不调用 API；它模拟三种模型输出，展示“能解析 JSON”与“通过业务校验”是两回事：

```bash
python3 lessons/1.5-结构化输出/examples/parse_and_validate.py
```

### 示例 2：DeepSeek JSON mode（可选）

`deepseek_json_mode.py` 用 `response_format={"type": "json_object"}` 请求订单抽取，再用本地验证器检查返回结果。运行前请确认当前 DeepSeek 模型和 API 版本支持 JSON Output；不支持时接口可能返回错误。

项目根目录 `.env` 需要：

```dotenv
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

运行会产生少量 API 消耗：

```bash
source .venv/bin/activate
python3 lessons/1.5-结构化输出/examples/deepseek_json_mode.py
```

观察两件事：响应是否能 `json.loads`，以及是否能通过业务校验。两者不能混为一谈。

---

## 三、测验

### 选择题（说明理由）

1. JSON mode 最准确的作用是什么？C 设置输出内容格式，但无法保证字段和取值符合要求，仍需校验
   A. 保证所有字段都符合业务规则
   B. 让模型自动查数据库
   C. 让输出通常成为可解析 JSON 对象，但字段仍需校验
   D. 让模型永远不产生幻觉

2. 对“退款 / 物流 / 商品 / 其他”这类固定分类，schema 中更合适的写法是？B 将合法取值都枚举出来
   A. `{"type": "string"}`
   B. `{"type": "string", "enum": ["refund", "logistics", "product", "other"]}`
   C. `{"type": "number"}`
   D. 不需要该字段

3. 模型返回 `{"amount": "199"}`，下列说法正确的是？A 结构合法，但 amount 值为字符串，不符合数字的要求
   A. 它是合法 JSON，但不符合 amount 为 number 的数据契约
   B. 它不是合法 JSON
   C. 只要 temperature 为 0 就一定没问题
   D. 应直接把它写入支付接口

4. 结构化输出后还要做业务校验，主要因为？B 只能保证结构准确，不能保证消费侧取值类型的准确性
   A. schema 会让模型完全不能输出
   B. 字段形状正确不代表金额、权限、事实或业务状态正确
   C. JSON 无法被 Python 解析
   D. 只为增加 token 消耗

### 简答题

1. 为“从售后文本抽取订单号、金额、问题类型”设计一个 JSON 数据契约：字段、类型、允许值、缺失值如何表示？
```json
schema = {
    "type": "object",
    "properties": {
        "order_id": {"type": "string"},
        "amount": {"type": "number"},
        "question_type": {"type": "string", "enum": ["refund", "logistics", "product", "other"]},
    },
    "required": ["order_id", "question_type"],
    "additionalProperties": False,
}
```
2. JSON mode 与 JSON schema 的约束能力有何不同？
JSON mode 不保证字段名、必填项、枚举和业务含义正确，而 JSON schema 通常会按 schema 限定对象形状和字段类型
3. 为什么 `json.loads` 成功后仍不能直接把结果用于退款或删除操作？
json.loads 只能校验字段是否符合 json 格式，而无法保证字段值一定符合业务要求，所以在使用数据进行操作之前，还需对字段属性和值做一次校验
4. 当模型返回不符合 schema 的内容时，给出一个有限、可观测的处理策略。
先确认不同模型对 schema 的支持差异，此外调用模型时可加上进行有限次数重试（比如3次），并且在每次失败时把不符合要求的属性或值打印到日志中

### 编程题

完成 [order_contract.py](exercise/order_contract.py) 的三个 TODO：

1. 实现 `build_order_schema()`，返回订单抽取的 JSON Schema。
2. 实现 `validate_order(data)`，校验字段、类型、枚举、范围和额外字段。
3. 实现 `parse_order_json(content)`，解析 JSON 文本后调用验证器；失败时统一抛出 `ValueError`。

运行：

```bash
python3 lessons/1.5-结构化输出/exercise/order_contract.py
```

验收标准：

- schema 有 `order_id`、`intent`、`amount`、`needs_human`、`confidence` 五个字段，且禁止额外字段。
- `intent` 只能是 `refund`、`logistics`、`product`、`other`。
- `amount` 只能是非负数字或 `null`；`confidence` 必须在 `0 ~ 1`；布尔值不能被当作数字。
- 解析器能拒绝无效 JSON、缺字段、错误类型、越界数值和额外字段。
- 能解释“JSON 可解析”和“通过业务校验”的区别。

### 观察记录

给一个你熟悉的 AI 功能设计 3～5 个字段的 JSON 契约，并说明其中一个字段为什么需要枚举、范围或 `null`。

本题忽略
