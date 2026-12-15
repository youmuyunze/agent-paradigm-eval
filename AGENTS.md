# AGENTS.md

本文件是写给 AI 编码代理的工程手册，和 README.md（写给人和面试官看的项目说明）分工不同。

## 项目是什么

Agent 推理范式实测：固定模型、固定任务集、固定工具，量化 CoT / ReAct / Plan-and-Execute 三种范式的成功率、token、耗时与失败模式。

## 环境与技术栈（已确定）

- 工作目录：`C:\Users\DELL\Documents\deepseek-harness\default-workspace\agent-paradigm-eval-20261214`
- 系统 / shell：Windows + PowerShell
- Python 3.13.9（全局 `python`，暂无 venv）
- Phase 1（三范式裸实现）：标准库 + `openai 3.69.1` + `pytest 9.2.0`
- Phase 2（轨迹特征失败预警）：`numpy 2.3.5`、`pandas 3.1.2`、`scikit-learn 1.10.0`、`torch 2.15.0`
- Phase 3（框架对照，后置，当前未安装）：LangChain / LangGraph / AutoGen
- 模型：`deepseek-chat`，`temperature=0`，`base_url=https://api.deepseek.com`
- 密钥放项目根目录 `.env`（`DEEPSEEK_API_KEY`），模板见 `config.example.env`；`.env` 已在 `.gitignore`，**永不提交、永不打印**
- 依赖文件：`requirements.txt`（Phase 1）、`requirements-ml.txt`（Phase 2）

## 目录

- `lab/`：`llm.py`（模型调用封装）、`tools.py`（共享工具）、三个裸实现 `cot_bare.py` / `react_bare.py` / `plan_bare.py`
- `forecast/`：Phase 2 可观测前缀特征与评估（`features.py`、`dataset.py`、`evaluate.py`、`run_phase2.py`）
- `tasks/` 任务集（`tasks.jsonl`）与判分规则
- `eval/` 判分 `grade.py` 与 runner `run.py`
- `reports/` Phase 2 结果（`phase2_results.json`，入库）
- `tests/` 单元测试
- `runs/` 运行输出（不入库）
- `notes/failures.md` 失败记录
- `docs/NEXT_WORK_PROMPT.md` MVP 阶段工作提示词（历史）
- `docs/PHASE2_PLAN.md` Phase 2 预注册计划、特征与评估口径

## 硬规则

1. 裸实现**不得** import langchain / autogen 等框架（框架对比以后单列）。
2. 三种范式共用同一套工具函数、同一题面、同一模型、同一 `max_steps`。
3. 判分脚本必须独立于范式，禁止用模型自评。
4. 每次 run 必须把 trace 写 JSON 到 `runs/`，记录 token、耗时、步数、failure_label。
5. 任何时候不把 API key 写进仓库。
6. 先跑通、再优化，不要把 v1 复杂化。

## 常用命令

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ml.txt
python -m pytest -q
python -m eval.run --tasks tasks/tasks.jsonl --paradigms cot,react,plan
python -m forecast.run_phase2 --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json
```

（`eval.run` 是约定的命令行入口，Phase 1 实现后必须保持这条可用；`forecast.run_phase2` 是 Phase 2 入口。）

## 阶段与当前状态

- Phase 1（已完成）：三范式裸实现、共享工具、独立判分、runner、19 个单元测试与 20 条任务完整基线；README 有结果表。
- Phase 2（已完成一版探索性检验）：12 维可观测前缀特征、5 个检查点、majority/rule/logistic/PyTorch MLP 同范式 5 折 group CV，以及 CoT→ReAct/Plan 的探索性迁移；结果与限制见 README 与 `reports/phase2_results.json`。ReAct/Plan 各仅 1 个失败、目标正类过少，不能判定跨范式迁移。
- Phase 3（可选、后置）：LangChain / LangGraph / AutoGen 框架对照。
- 当前进度：Phase 1 + M2 已完成（20 条任务 × 3 范式 × 1 次）；Phase 2 探索性一版已跑通并记录（探索性质，不宣称原创/正结果）；下一步可扩大样本/重复次数或做可选 Phase 3。

## 工作流

- 每个改动一个 commit，信息用动词开头。
- 实验完成后把结果表更新进 README 的指标节。
- 每次修改文件前先用一句话说明要改什么、为什么；不要不解释就改代码或给方案断片。
- 失败和异常记录进 `notes/failures.md`。
