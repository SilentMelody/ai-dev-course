# 第 5.5 课：可视化编排工具

> 前置知识：5.1～5.4

## 本课目标

- 比较 Dify、Coze 和 n8n 的适用场景
- 搭建并验收一个可导出的低代码流程

---

## 一、解释

### 选择与你的输入输出相符的平台

Dify 适合知识库和模型为主的应用。Coze 以 Bot、插件和工作流为入口。n8n 常用于跨服务自动化，并可在本地运行。选型时关注部署位置、身份、连接器、凭据存储、可观测性和工作流导出。连接真实应用前先用虚构数据验证字段映射。

### n8n 实操

在本地新建 workflow。添加 Manual Trigger，再接 Edit Fields，创建布尔字段 has_receipt，先设为 true。连接 If，配置布尔条件为 has_receipt 等于 true。两个出口分别接 Edit Fields，写入 status=ready 和 status=need_details。在执行页分别验证 true 和 false，只读取相应输出。导出不含凭据的工作流 JSON，记录平台版本及两种输入输出。

---

## 二、示例

从项目根目录运行。

```bash
python3 lessons/5.5-可视化编排工具/examples/demo.py
```

先用脚本固定三种样例的预期结果，再在低代码流程执行相同输入。缺字段的情形可通过默认值节点补齐。

---

## 三、测验

### 简答与观察

1. 如何处理布尔 true 和字符串 "true"？
2. 迁移平台前需要验证哪些连接器和凭据设置？
3. 导出流程后如何验证版本差异？

### 编程题

完成 [practice.py](exercise/practice.py) 的 TODO，再运行内置验收。

```bash
python3 lessons/5.5-可视化编排工具/exercise/practice.py
```


- `validate_flow`：平台无关定义的合法性（唯一入口、无环、引用完整）。
- `to_n8n`：导出 nodes + connections，保持定义顺序。
- `to_dify`：导出 graph.nodes + graph.edges，边顺序确定。
