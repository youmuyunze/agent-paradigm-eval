# AGENTS.md

本文件是写给 AI 编码代理的工程手册，和 README.md（写给人和面试官看的项目说明）分工不同。

## 项目是什么

**MVP 核心**：只用可观测轨迹前缀特征做早期失败预警，并检验预测器能否跨 CoT / ReAct / Plan-and-Execute 迁移（6 个源→目标方向）。

三范式（CoT / ReAct / Plan-and-Execute）对照采样是生成 trace 与失败标签的数据底座；Phase 3 框架对照是扩展，不是 MVP 核心。

## 环境与技术栈（已确定）

- 工作目录：`C:\Users\DELL\Documents\deepseek-harness\default-workspace\agent-paradigm-eval-20261214`
- 系统 / shell：Windows + PowerShell
- Python 3.13.9（全局 `python`，暂无 venv）
- Phase 1（三范式裸实现）：标准库 + `openai 3.69.1` + `pytest 9.2.0`
- Phase 2（轨迹特征失败预警）：`numpy 2.3.5`、`pandas 3.1.2`、`scikit-learn 1.10.0`、`torch 2.15.0`
- Phase 3（框架对照，已安装一版）：LangChain 1.7.0、LangGraph 1.3.3、AutoGen 0.7.5
- 模型：`deepseek-chat`，`temperature=0`，`base_url=https://api.deepseek.com`
- 密钥放项目根目录 `.env`（`DEEPSEEK_API_KEY`），模板见 `config.example.env`；`.env` 已在 `.gitignore`，**永不提交、永不打印**
- 依赖文件：`requirements.txt`（Phase 1）、`requirements-ml.txt`（Phase 2）、`requirements-framework.txt`（Phase 3）

## 目录

- `lab/`：`llm.py`（模型调用封装）、`tools.py`（共享工具）、三个裸实现 `cot_bare.py` / `react_bare.py` / `plan_bare.py`
- `forecast/`：MVP 核心（可观测前缀特征、在线固定步检查点、同范式预警、任务留出的全部 6 方向跨范式迁移评估、`run_mvp.py` / `run_phase2.py` / `train.py` / `predict.py` / `grade_sensitivity.py`）；核心创新（`core_labels.py` 双标签、`core_dataset.py`、`core_eval.py` bootstrap/Holm/决策诊断、`run_core_innovation.py` 核心可复现 CLI）
- `frameworks/`：扩展 Phase 3 LangChain / LangGraph / AutoGen 适配器（`langchain_react.py` / `langchain_plan.py` / `autogen_react.py`）
- `tasks/`：`tasks.jsonl`（基础 20 条）、`hard_tasks.jsonl`（hard 28 条）、`extra_tasks.jsonl`（extra 24 条）、`extra2_tasks.jsonl`（extra2 32 条）、`all_tasks.jsonl`（48 条）、`all_tasks_expanded.jsonl`（72 条）、`all_tasks_v3.jsonl`（104 条）与判分规则
- `scripts/build_hard_tasks.py` / `scripts/build_extra_tasks.py` / `scripts/build_extra2_tasks.py`：生成 hard / extra / extra2 任务与夹具
- `eval/` 判分 `grade.py` 与 runner `run.py`（含框架 paradigm 名）
- `reports/` MVP 核心结果与 MLP artifacts（`phase2_results.json`、`grade_sensitivity.json`、`phase2_results_repeat_t07.json`、`grade_sensitivity_repeat_t07.json`、`phase2_mlp_*.pt`，以及 `phase2_results_72.json`、`grade_sensitivity_72.json`、`phase2_results_48.json`、`grade_sensitivity_48.json` 归档，入库）；核心创新结果 `core_innovation_results.json` 与报告 `CORE_INNOVATION_REPORT.md`
- `tests/` 单元测试
- `runs/` 运行输出（不入库）
- `notes/failures.md` 失败记录
- `docs/NEXT_WORK_PROMPT.md` 三范式数据底座阶段工作提示词（历史）
- `docs/PHASE2_PLAN.md` MVP 核心（原 Phase 2）预注册计划、特征与评估口径
- `docs/REPEAT_PROTOCOL.md` 受控独立重复采样协议（temperature=0.7，repeats=2）与最终结论
- `docs/CORE_INNOVATION_PROTOCOL.md` 核心创新预注册协议（双标签、F0/F1、在线检查点、6 方向任务留出迁移、目标侧校准、bootstrap/Holm、判定阈值）
- `docs/CORE_INNOVATION_PROMPT.md` 核心创新工作提示词
- `docs/PHASE3_PLAN.md` 扩展 Phase 3 框架对照计划与限制

## 硬规则

1. 裸实现**不得** import langchain / autogen 等框架（框架对比以后单列）。
2. 三种范式共用同一套工具函数、同一题面、同一模型、同一 `max_steps`。
3. 判分脚本必须独立于范式，禁止用模型自评。
4. 每次 run 必须把 trace 写 JSON 到 `runs/`，记录 token、耗时、步数、failure_label。
5. 任何时候不把 API key 写进仓库。
6. 先跑通、再优化，不要把 v1 复杂化。
7. 早期失败预警特征只允许来自可观测轨迹前缀（不含 `success`/`failure_label`、隐藏状态、最终答案内容或未来事件）；主模型使用 9 维 `PRIMARY_FEATURE_NAMES`（排除 `has_answer`/`plan_parse_failed`/`format_hint_count` 三个结果邻近特征，后者仅在诊断/rule 基线中出现）；评估按 `task_id` 做分组划分；跨范式迁移必须按 `task_id` 留出目标任务组；不宣称原创或因果。

## 常用命令

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ml.txt
python -m pip install -r requirements-framework.txt
python -m pytest -q
python -m eval.run --tasks tasks/tasks.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks_expanded.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks_v3.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks_v3.jsonl --paradigms cot,react,plan --repeat 2 --temperature 0.7
python -m eval.run --tasks tasks/tasks.jsonl --paradigms langchain_react,langchain_plan,autogen_react --repeat 1
python -m forecast.run_mvp --runs-dir runs --dataset-out runs/phase2_features_v3.jsonl --out reports/phase2_results.json
python -m forecast.run_phase2 --runs-dir runs --dataset-out runs/phase2_features_v3.jsonl --out reports/phase2_results.json  # 历史同名入口，同逻辑
python -m forecast.run_mvp --runs-dir runs --all-repeats --temperature 0.7 --dataset-out runs/phase2_features_repeat_t07.jsonl --out reports/phase2_results_repeat_t07.json
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl tasks/extra_tasks.jsonl tasks/extra2_tasks.jsonl --out reports/grade_sensitivity.json
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl tasks/extra_tasks.jsonl tasks/extra2_tasks.jsonl --all-repeats --temperature 0.7 --out reports/grade_sensitivity_repeat_t07.json
python -m forecast.train --runs-dir runs --out-dir reports
python -m forecast.run_core_innovation --runs-dir runs --temperature 0.7 --dataset-out runs/core_innovation_features.jsonl --out reports/core_innovation_results.json
```

（`eval.run` 是约定的命令行入口，数据底座实现后必须保持可用；`forecast.run_mvp` 是 MVP 核心入口；`forecast.run_phase2` 保留兼容；`forecast.grade_sensitivity` 是判分敏感性入口；`forecast.train/predict` 是预测器 artifact 入口；`forecast.run_core_innovation` 是核心创新预注册实验入口。）

## 阶段与当前状态

- 数据底座（Phase 1 + M2，已完成）：三范式裸实现、共享工具、独立判分、runner、35 个单元测试；基础 20 条、48 条、72 条、104 条任务基线完成；README 有结果表。
- **核心创新（M4，本阶段推进）**：按 `docs/CORE_INNOVATION_PROTOCOL.md`，在 624 payload（104 条 × 3 范式 × 2 repeats，temp=0.7）上完成双标签（归一化 exact 主标签：CoT 失败 135/208、ReAct 6/208、Plan 26/208；严格 exact 翻转 32 条）、9 维 F0 vs 15 维 F1（含 6 维事件级可观测特征）、在线 k1–k6 同范式 5 折 task 分组 CV、6 方向任务留出 zero-shot 迁移、目标侧 Platt 校准、task-level bootstrap CI、Holm 校正与固定 10% FPR 决策诊断。结果 `reports/core_innovation_results.json`、`reports/CORE_INNOVATION_REPORT.md`。核心结论：同范式 CoT k1 F1 MLP AUROC .961 / AUPRC lift .329 / recall .852，Plan k1 MLP .967/.771/.846，ReAct 归一化后仅 6 正类不可评估；跨范式仅 CoT→Plan（F0/F1 logistic lift .695/.672，Holm .428）与 ReAct→Plan（F0 .632，但 F1 -.007）出现点估计信号，共 2/6，均未通过 Holm 校正，整体判定“证据不足、偏向不支持稳定跨范式迁移”；目标侧校准无统一改善；平均提前步数 0–1，早期提前量有限。不宣称首次/原创/绝对不可能。
- **MVP 核心（原 Phase 2，已完成第二版协议 + 受控独立重复采样）**：104 条任务 × 3 范式 = 312 payload 主线；另做 104 条 × 3 范式 × 2 repeats、temperature=0.7 的 624 个独立重复采样 payload（`docs/REPEAT_PROTOCOL.md`，与主线严格分表）。在线 k1/k2/k3/k4/k6 固定步检查点 + 离线 first/p25/p50/p75/last 回顾附录；主模型 9 维纯前缀特征（排除 `has_answer`/`plan_parse_failed`/`format_hint_count`，后者仅诊断/rule 基线）；同范式按 task_id 5 折 GroupKFold；跨范式 CoT/ReAct/Plan 全部 6 个源→目标方向按 task_id 留出目标任务组（`task_held_out=True`）；分桶失败统计 + 严格 exact vs 数值归一化判分敏感性（主线 `reports/grade_sensitivity.json` 16 条翻转；重复采样 `reports/grade_sensitivity_repeat_t07.json` 32 条翻转）。重复采样失败正类：CoT 135/208、ReAct 22/208、Plan 42/208；同范式 CoT k1 弱到中等（MLP AUROC .727 / AUPRC .760）、Plan k1 中等（MLP .832/.721，recall@10%FPR .571），ReAct 仍弱；跨范式 6 方向 k1 除 CoT→Plan logistic .703 外均接近随机/反转，MLP 0.47–0.61，k2 后无稳定信号；**结论：在当前任务分布、模型、提示与预算下不支持“预测器能跨 CoT/ReAct/Plan 稳定迁移”（作为不支持/不可行证据，不宣称原创；不是绝对不可能证明）**。结果见 `reports/phase2_results_repeat_t07.json` 与 README。
- 扩展（Phase 3，已完成一版探索性框架对照，基础 20 条）：LangChain ReAct 1.000、LangChain Plan 0.950、AutoGen ReAct 1.000；与裸实现不是严格等提示词对照，详见 README。
- 当前进度：MVP 核心第二版协议 + 104 条扩题已实现并可命令行复现；三范式对照是数据底座，框架对照是扩展。104 条扩题后 ReAct 仅 +2/Plan +3 失败，加题路径边际收益下降；下一步需按用户 m01716 检查并更换更针对失败模式的路径（或受控独立重复采样），不要继续盲目堆简单题。

## 工作流

- 每个改动一个 commit，信息用动词开头。
- 实验完成后把结果表更新进 README 的指标节。
- 每次修改文件前先用一句话说明要改什么、为什么；不要不解释就改代码或给方案断片。
- 失败和异常记录进 `notes/failures.md`。
