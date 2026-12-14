# AGENTS.md

本文件是写给 AI 编码代理的工程手册，和 README.md（写给人和面试官看的项目说明）分工不同。

## 项目是什么

Agent 推理范式实测：固定模型、固定任务集、固定工具，量化 CoT / ReAct / Plan-and-Execute 三种范式的成功率、token、耗时与失败模式。

## 环境

- Python 3.13；依赖：`openai`（DeepSeek OpenAI 兼容接口）、`pytest`
- 模型：`deepseek-chat`，`temperature=0`
- 密钥放 `.env`（`DEEPSEEK_API_KEY`），模板见 `config.example.env`；`.env` 已在 `.gitignore`，**永不提交**

## 目录

- `lab/` 三个裸实现：`cot_bare.py` / `react_bare.py` / `plan_bare.py`
- `tasks/` 任务集（`tasks.jsonl`）与判分规则
- `eval/` 判分与汇总脚本
- `runs/` 运行输出（不入库）
- `notes/failures.md` 失败记录

## 硬规则

1. 裸实现**不得** import langchain / autogen 等框架（框架对比以后单列）。
2. 三种范式共用同一套工具函数、同一题面、同一模型、同一 `max_steps`。
3. 判分脚本必须独立于范式，禁止用模型自评。
4. 每次 run 必须把 trace 写 JSON 到 `runs/`，记录 token、耗时、步数、failure_label。
5. 任何时候不把 API key 写进仓库。
6. 先跑通、再优化，不要把 v1 复杂化。

## 常用命令

（待填：安装依赖、跑评测、判分）

## 工作流

- 每个改动一个 commit，信息用动词开头。
- 实验完成后把结果表更新进 README 的指标节。
