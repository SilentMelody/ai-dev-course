# 前端 → AI 应用 / Agent 全栈 · 实战课程

一套面向**有前端背景**的学习者的 AI 工程课程：从调通 API，到 RAG、Agent、工作流、
评估与部署，最后完成一个能演示、能讲清楚的作品。

- 课程路线与周期：[学习计划](docs/学习计划.md)
- 课程目录（42 个课程单元）：[lessons/README.md](lessons/README.md)
- 改造记录与后续路线：[课程优化说明](docs/课程优化说明.md)
- 阶段验收标准：[阶段 2](docs/阶段2验收.md)、[阶段 3](docs/阶段3验收.md)、[阶段 4](docs/阶段4验收.md)、[阶段 5](docs/阶段5验收.md)、[阶段 6](docs/阶段6验收.md)

## 网页学习手册

用浏览器打开 [学径 · AI 应用开发学习手册](web/index.html)，从课程地图选一课即可开始。网页包含 8 个阶段的 42 个单元，可以离线阅读讲义、查看示例源码、操作教学实验和回答随堂题。收藏和手动标记的学习进度保存在当前浏览器，与命令行练习验收分别记录。

要让网页使用项目根目录的 `.env`，安装下面的 Python 依赖后，在项目根目录运行 `python3 serve_study.py`，然后访问 <http://127.0.0.1:8764/>。课程讲义或源码更新后，使用装有 `markdown-it-py` 的 Python 运行 `python web/build.py` 刷新离线内容。

浏览器里保存的 DeepSeek Key 优先使用。没有手动保存 Key 时，本地服务会读取 `.env` 的 `DEEPSEEK_API_KEY`，由服务端向 DeepSeek 发起请求。直接打开 HTML 文件时，可以在「学习空间 → API Keys」填入 Key，测试成功后保存到当前浏览器。可从完整讲义末尾跳转到「示例与练习」。展开原课题目，可提交选择题、简答题或练习代码，由 DeepSeek 批阅。代码采用静态审阅，实际运行结果以原练习的验收脚本为准。编程题下方的「查看答案」可离线打开该课 `answers/` 目录中的参考实现。测试和批阅会请求 DeepSeek 并产生 API 用量。

## 这套课的特点

1. **双轨示例**：每个知识点都有「离线示例（可复现、不花钱）」+「真实模型示例（有不确定性）」。
   离线示例把契约定清楚，真实示例练模型不听话时怎么办。
2. **练习带内置验收**：每个练习 2~3 个 TODO，跑通即验收，不是"看懂就行"。
3. **前端是主线之一**：Python 课程 + TS/Next.js 支线（[0.5](lessons/0.5-TS-AI-SDK/README.md)），
   流式 UI、工具结果卡片、轨迹面板都是可交付物。
4. **评估优先**：检索有 hit@k / MRR，生成有配对评估与 judge 校准，不是"感觉还行"。
5. **抗枯燥设计**：每课按「猜 → 跑 → 改 → 测」20 分钟闭环组织，`study.py` 负责推下一步、判验收、记进度。
   方法见 [学习方法](docs/学习方法.md)。

## 快速开始

```bash
# 1. Python 环境
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. 配置密钥（不要提交 .env）
cp .env.example .env
# 编辑 .env：DEEPSEEK_API_KEY / DEEPSEEK_BASE_URL / DEEPSEEK_MODEL

# 3. 国内网络下载 embedding 模型
export HF_ENDPOINT=https://hf-mirror.com

# 4. 第一课
python3 lessons/0.3-LLM-API-接入/examples/chat_once.py

# 5. 之后每天从这里开始
python3 study.py
```

## 课程地图

| 阶段 | 主题 | 代表产出 | 真实模型示例 |
| --- | --- | --- | --- |
| 0 | 环境与 Python | 终端 + 网页聊天 demo | `chat_once.py`、`chat_sdk.py` |
| 1 | LLM 认知与提示工程 | 提示词模板库 + 结构化输出 | `deepseek_multi_turn.py`、`deepseek_json_mode.py` |
| 2 | API 应用开发 | 流式聊天 + 工具调用应用 | `deepseek_stream_complete.py`、`deepseek_tool_call.py` |
| 3 | RAG | 知识库问答 + 引用 + 评估报告 | `embedding_model.py`、`chroma_demo.py`、`retrieval_eval.py` |
| 4 | Agent 核心 | 多工具 Agent + 轨迹面板 | `react_agent.py`、`self_correction.py`、`loop_budget.py` |
| 5 | 工作流编排 | 多 Agent 工作流 + 人工审批 | `supervisor.py`、`langgraph_demo.py` |
| 6 | 工程化 | 可评估、可监控、可部署 | `eval_runner.py` |
| 7 | 综合实战 | 毕业项目 + 评估报告 | — |

TS 支线：[0.5 TS + AI SDK](lessons/0.5-TS-AI-SDK/README.md)。

## 三分钟验证

```bash
source .venv/bin/activate

# 离线示例（不花钱）
python3 lessons/4.2-ReAct模式/examples/demo.py
python3 lessons/3.4-检索管道/examples/retrieval_pipeline.py

# 真实模型（每次几分钱）
python3 lessons/4.2-ReAct模式/examples/react_agent.py
python3 lessons/4.4-循环与终止/examples/loop_budget.py --max-steps 2
python3 lessons/6.1-评估体系/examples/eval_runner.py

# 练习（未完成时停在第一个 TODO）
python3 lessons/4.2-ReAct模式/exercise/practice.py
```

## 目录结构

```text
lessons/
  0.x ~ 7/            每课一个目录：README + examples/ + exercise/
  _shared/            共用工具（embedding）
  README.md           课程总目录
docs/                 学习计划、阶段验收、改造记录
requirements.txt      运行依赖
```

每课的标准结构：

```text
lessons/4.2-ReAct模式/
├── README.md               讲解 + 示例说明 + 测验 + 练习规格
├── examples/
│   ├── demo.py             离线、可复现
│   └── react_agent.py      真实模型
└── exercise/practice.py    3 个 TODO + 内置验收
```

## 成本说明

真实模型示例每次运行约 2~12 次小请求，单次成本在几分钱量级。
所有离线示例、检索评估、练习验收都不调用模型，可以无限跑。
