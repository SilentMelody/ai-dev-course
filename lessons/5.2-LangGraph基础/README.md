# 第 5.2 课：LangGraph 基础

> 前置知识：5.1

## 本课目标

- 声明状态与节点更新
- 构造三节点图并观察条件路由

---

## 一、解释

### 状态是图节点间的契约

用 TypedDict 描述输入和由节点补充的字段。节点收到当前状态，返回局部更新。普通键通常覆盖旧值，需要累积或并发写时可为键选择 reducer。初次设计时给每项输出确定负责节点，便于调试。

### 从 START 到 END

构建 StateGraph，注册节点和边，compile 后使用 invoke 获取最终状态。条件边由路由函数选择目标。三个工作节点依次标准化输入、分类和输出。复制出一个人工分支后，用分类状态决定进入哪个节点。

---

## 二、示例

从项目根目录运行。

```bash
python3 lessons/5.2-LangGraph基础/examples/demo.py
```

本地脚本通过字典观察状态如何累积。下方的独立示例使用 LangGraph 执行同一组节点。

---

## 三、测验

### 简答与观察

1. 为什么节点应返回自己的局部更新？
2. 两个并行节点写入相同字段时，需要定义什么规则？
3. 为 manual 添加条件边后，使用哪些输入验证两条分支？

### 编程题

完成 [practice.py](exercise/practice.py) 的 TODO，再运行内置验收。

```bash
python3 lessons/5.2-LangGraph基础/exercise/practice.py
```

- 实现可在条件边中复用的路由函数。
- 把 LangGraph 示例的 classify → reply 替换成条件边，检查图输出。

## LangGraph 实操

在 Python 3.11+ 的虚拟环境运行以下命令。运行图不需要模型密钥。

```bash
python3 -m pip install 'langgraph>=1,<2'
python3 lessons/5.2-LangGraph基础/examples/langgraph_demo.py
```

用 add_conditional_edges 注册练习完成的路由，并让 reply 和 human 两条路径都连到 END。
