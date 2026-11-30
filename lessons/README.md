# 课程目录

> 不知道从哪开始？在仓库根目录运行 `python3 study.py`：它会推下一课、给 20 分钟任务清单、判练习是否通过。
> 学习方法见 [学习方法](../docs/学习方法.md)。

按 [学习计划](../docs/学习计划.md) 顺序学习。每节新增课程提供讲解、本地示例和带内置验收的编程练习。先运行示例，再填写 `exercise/` 中的 TODO。示例使用 Python 3.11+，请先激活项目虚拟环境。LangGraph、低代码平台和容器实操的依赖写在对应课件。

## 两种示例，别只跑一种

- **离线示例**（`demo.py`）：确定性脚本，不花钱、可复现，用来把**数据结构与契约**定下来。
- **真实模型示例**（`deepseek_*.py` / `react_agent.py` / `self_correction.py` / `loop_budget.py` / `supervisor.py` / `eval_runner.py`）：会调用 API、产生少量费用，用来练**模型不听话时怎么办**。

从阶段 3 起，只跑离线示例不足以通过阶段验收。各阶段真实示例：

| 阶段 | 真实模型示例 |
| --- | --- |
| 0 | `0.3/examples/chat_once.py`、`chat_sdk.py` |
| 1 | `1.3/deepseek_multi_turn.py`、`1.5/deepseek_json_mode.py` |
| 2 | `2.2/deepseek_stream_complete.py`、`2.3/deepseek_tool_call.py` |
| 3 | `3.1/embedding_model.py`、`3.2/evaluate_chunking.py`、`3.3/chroma_demo.py`、`3.4/retrieval_pipeline.py`、`3.5/deepseek_rag.py`、`3.6/rerank.py`、`3.7/retrieval_eval.py` |
| 4 | `4.2/react_agent.py`、`4.3/self_correction.py`、`4.4/loop_budget.py` |
| 5 | `5.4/supervisor.py` |
| 6 | `6.1/eval_runner.py` |

依赖：`openai`、`httpx`、`python-dotenv`、`langgraph`、`fastembed`、`chromadb`（见根目录 `requirements.txt`）。
阶段 3 首次运行会下载约 100MB 的中文 embedding 模型到 `.cache/huggingface`；国内网络先 `export HF_ENDPOINT=https://hf-mirror.com`。

## 阶段 0 · 环境与 Python 准备

- [0.1 python 速成](0.1-python-速成/README.md)
- [0.2 异步与网络请求](0.2-异步与网络请求/README.md)
- [0.3 LLM API 接入](0.3-LLM-API-接入/README.md)
- [0.4 前端AI后端协作](0.4-前端AI后端协作/README.md)
- [0.5 TS + AI SDK 支线](0.5-TS-AI-SDK/README.md)（Next.js 全栈，建议在阶段 2 后插入）

## 阶段 1 · LLM 认知与提示工程

- [1.1 LLM工作原理 直觉层](1.1-LLM工作原理-直觉层/README.md)
- [1.2 生成参数](1.2-生成参数/README.md)
- [1.3 消息结构与角色](1.3-消息结构与角色/README.md)
- [1.4 提示工程基础](1.4-提示工程基础/README.md)
- [1.5 结构化输出](1.5-结构化输出/README.md)
- [1.6 幻觉与限制](1.6-幻觉与限制/README.md)

## 阶段 2 · LLM API 应用开发

- [2.1 Chat Completions完整用法](2.1-Chat-Completions完整用法/README.md)
- [2.2 流式输出](2.2-流式输出/README.md)
- [2.3 Function Calling](2.3-Function-Calling/README.md)
- [2.4 多轮会话状态](2.4-多轮会话状态/README.md)
- [2.5 成本与延迟](2.5-成本与延迟/README.md)
- [2.6 工程健壮性](2.6-工程健壮性/README.md)
- [阶段 2 小结与项目验收](../docs/阶段2验收.md)

## 阶段 3 · RAG 检索增强生成

- [3.1 Embedding与相似度](3.1-Embedding与相似度/README.md)
- [3.2 文本切分](3.2-文本切分/README.md)
- [3.3 向量数据库](3.3-向量数据库/README.md)
- [3.4 检索管道](3.4-检索管道/README.md)
- [3.5 RAG提示词组装](3.5-RAG提示词组装/README.md)
- [3.6 RAG进阶](3.6-RAG进阶/README.md)
- [3.7 RAG评估](3.7-RAG评估/README.md)
- [阶段 3 小结与项目验收](../docs/阶段3验收.md)

## 阶段 4 · Agent 核心

- [4.1 Agent核心概念](4.1-Agent核心概念/README.md)
- [4.2 ReAct模式](4.2-ReAct模式/README.md)
- [4.3 工具系统设计](4.3-工具系统设计/README.md)
- [4.4 循环与终止](4.4-循环与终止/README.md)
- [4.5 记忆体系](4.5-记忆体系/README.md)
- [4.6 规划模式](4.6-规划模式/README.md)
- [阶段 4 小结与项目验收](../docs/阶段4验收.md)

## 阶段 5 · 工作流编排

- [5.1 工作流与Agent](5.1-工作流与Agent/README.md)
- [5.2 LangGraph基础](5.2-LangGraph基础/README.md)
- [5.3 分支与循环](5.3-分支与循环/README.md)
- [5.4 多Agent模式](5.4-多Agent模式/README.md)
- [5.5 可视化编排工具](5.5-可视化编排工具/README.md)
- [5.6 生产注意事项](5.6-生产注意事项/README.md)
- [阶段 5 小结与项目验收](../docs/阶段5验收.md)

## 阶段 6 · 工程化与评估

- [6.1 评估体系](6.1-评估体系/README.md)
- [6.2 可观测性](6.2-可观测性/README.md)
- [6.3 安全](6.3-安全/README.md)
- [6.4 性能与成本优化](6.4-性能与成本优化/README.md)
- [6.5 部署](6.5-部署/README.md)
- [阶段 6 小结与项目验收](../docs/阶段6验收.md)

## 阶段 7 · 综合实战

- [毕业项目、练习与评估模板](7-综合实战/README.md)
