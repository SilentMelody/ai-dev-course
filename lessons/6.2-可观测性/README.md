# 第 6.2 课：可观测性（链路、用量与费用）

> 前置知识：2.5、5.6

## 本课目标

- 用 trace_id 和父子 span 表示一次完整调用
- 把模型用量、成本与失败关联到节点

---

## 一、解释

### 建模一次请求的调用树

trace_id 串起请求、检索、模型和工具。每个 span 带自己的 ID、parent_id、耗时、状态、服务名以及允许记录的属性。请求和工具时间可能重叠，端到端延迟从根 span 读取。模型用量从叶子调用汇总，避免父子双计。

### 从本地日志过渡到追踪平台

统一用量和价格版本，通过仪表板关联错误率、p95 和单次成本。采样时考虑保留异常。LangSmith 适合追踪 LangChain 与 LangGraph 产物，Langfuse 可记录调用、输入输出和评估。接入前确定数据清理与留存规则。

---

## 二、示例

从项目根目录运行。

```bash
python3 lessons/6.2-可观测性/examples/demo.py
```

检查三个 span 是否共享 trace_id，以及各子 span 的 parent_id。加入一条失败调用，观察根节点和子节点状态。

---

## 三、测验

### 简答与观察

1. 为什么并行子调用的耗时不能简单相加？
2. 错误率与每个节点的日志如何关联？
3. 哪些 prompt 内容应在送往追踪平台前脱敏？

### 编程题

完成 [practice.py](exercise/practice.py) 的 TODO，再运行内置验收。

```bash
python3 lessons/6.2-可观测性/exercise/practice.py
```

- `Span`：上下文管理器，自动记录耗时与成功/失败状态。
- `build_tree`：按 parent_id 还原调用树，字段白名单、不修改输入。
- `cost_summary`：按 input/output 用量汇总 token 与费用（Decimal 或浮点均可，保留 6 位）。
- 加练：区分"真实零消耗"和"供应商未返回 usage"的事件。

## 追踪平台实操

选一个测试项目，并使用本课的合成数据。在 LangSmith 中可用 `@traceable` 标注 request、retrieve 和 complete，在界面展开整个 trace 查看父子关系。在 Langfuse 中可以用 `start_as_current_observation` 创建根 span 与内层 generation，随后更新 usage details 并 flush。凭据通过本地环境变量读取。以平台当前 Python SDK 安装与配置说明为准，记录一条成功请求和一条失败请求的链路。
