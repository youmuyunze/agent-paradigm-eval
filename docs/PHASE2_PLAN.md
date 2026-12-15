# MVP 核心预注册计划：只用可观测轨迹特征的早期失败预警与预测器跨范式迁移（原 Phase 2 编号）

> **MVP 定义**：项目目的必须满足——只用可观测轨迹特征做早期失败预警，并检验预测器能否跨 CoT / ReAct / Plan-and-Execute 迁移。三范式（CoT / ReAct / Plan）对照采样是数据底座，不是最终目的。
>
> 状态：2026-12-15 预注册并执行一版；执行结果见 `reports/phase2_results.json` 与 README 的“MVP 核心结果”节。原则：只看可观测轨迹，不宣称原创，负结果如实记录。

## 数据来源与去重

- 来源：`runs/*.json`（Phase 1 的 run payload：`task_id`、`paradigm`、`timestamp`、`repeat`、`config`、`result`）。
- 去重：每个 `(task_id, paradigm)` 取 `timestamp` 最新的 payload；当前执行数据为基础 20 + hard 28 = 48 条任务 × 3 范式 = 144 个 payload（每检查点 144 行，5 个检查点共 720 行）。
- 标签：`label = 0 if result.success else 1`（即最终是否失败）；仅用于评估，绝不进入特征。
- 范式：`cot`、`react`、`plan`。

## 检查点（prefix checkpoints）

对每个 run 的轨迹按步切分（每个 `thought` 或 `plan` 事件开启一步，之后附着的 `action` / `observation` / `answer` 归入该步）。按预注册进度取前缀：

| checkpoint | 前缀步数（总步数 T） |
|---|---|
| `first` | 1 |
| `p25` | ceil(0.25 × T)，至少 1 |
| `p50` | ceil(0.50 × T) |
| `p75` | ceil(0.75 × T) |
| `last` | T |

说明：这是**离线按完整轨迹长度划分进度**的分析口径，便于比较不同范式；不是在线部署触发器。在线部署应使用固定步数/预算触发，留作后续工作。每个 checkpoint 生成一行样本。

## 特征（仅可观测，12 维）

不包含隐藏状态、最终 `success`/`failure_label`、题目标签、最终答案内容或任何未来事件。全部来自当前前缀的 trace 事件：

1. `progress_ratio`：`prefix_steps / max_steps`
2. `tokens_latest`：当前步模型输出 token 数
3. `tokens_cum`：前缀累计模型输出 token 数
4. `token_growth_ratio`：当前步 token / 前面步平均 token（仅 1 步时为 1.0）
5. `n_tool_actions`：前缀内非 `finish` 的 action 数
6. `repeat_action_rate`：前缀内重复 action（内容相同）占比
7. `error_obs_rate`：含错误关键词的 observation 占比
8. `format_hint_count`：格式提示类 observation 次数
9. `step_done_count`：出现 `STEP_DONE` 的事件数
10. `has_answer`：前缀内是否已有非空 answer 事件（0/1）
11. `plan_parse_failed`：前缀内 plan 事件解析失败或出现 `plan_parse_error`（0/1）
12. `plan_step_count`：最近一次成功解析的 plan 步骤数（无 plan 为 0）

数据集中每行保存：`task_id`、`paradigm`、`run_timestamp`、`checkpoint`、`prefix_steps`、`total_steps`、`label`、`success`、`failure_label`、`features`（上述 12 维向量）。

## 模型与评估

### 同范式内（within-paradigm）

- 划分：**按 `task_id` 分组 5 折 GroupKFold（shuffle=True, seed=0）**，避免同一任务跨折泄漏；所有指标基于 out-of-fold 预测。
- 基线/模型：
  - `majority`：每折训练集正类比例。
  - `rule`：固定风险分 = `2*plan_parse_failed + format_hint_count + error_obs_rate + 0.5*repeat_action_rate + (0.5 if not has_answer else 0)`。
  - `logistic`：StandardScaler + LogisticRegression(max_iter=1000)。
  - `mlp`：小型 PyTorch MLP（12→16→8→1，ReLU，Adam lr=0.01，150 epochs，seed=0），特征在模型内标准化。
- 指标：AUROC、AUPRC、10% FPR 下的 recall、Brier score；同时记录 n、n_positive、n_negative、状态。

### 跨范式迁移（cross-paradigm，全部源→目标方向）

- 源范式与目标范式分别取 `{cot, react, plan}`，枚举所有有序且 `source != target` 的组合（共 6 个方向：`cot→react`、`cot→plan`、`react→cot`、`react→plan`、`plan→cot`、`plan→react`），每个检查点分别训练 `majority` / `logistic` / `mlp`（源数据为对应 checkpoint 的源范式行），直接预测目标范式对应 checkpoint 的行。
- 每个结果记录 `source`、`target`、`checkpoint`、`model`、`n_source`、`n_target`、`n_positive_source`、`n_positive_target`、`n_classes_source`、`status` 与指标；结果结构为 `cross_paradigm[checkpoint][source][target][model]`。
- 不把跨范式结果表述为“已证明可行”或“已证明不可行”；当前 48 条任务下 CoT 31 失败、ReAct 5 失败、Plan 10 失败，源/目标正类都少，在报告中明确标注源目标正类数量并仅作描述性 AUROC/AUPRC/recall。

### 限制（预注册时已知）

- 48 条任务（基础 20 + hard 28）、3 范式、每组合 1 次运行；样本仍小、指标方差大；所有结果是探索性。
- 检查点按完整轨迹长度划分，使用到了最终长度（非在线可部署）；特征本身不使用未来信息。
- 中文任务集、固定 `deepseek-chat`、固定 `max_steps=12`，不能外推到其他模型/框架。
- 跨范式迁移目标正类仍少（ReAct 5 个失败、Plan 10 个失败），只能作为后续扩大样本的起点；不能判定迁移是否可行。

## 产出

- `forecast/features.py`、`forecast/dataset.py`、`forecast/evaluate.py`、`forecast/run_mvp.py`、`forecast/run_phase2.py`、`forecast/train.py`、`forecast/predict.py`
- `tests/test_forecast_features.py`、`tests/test_forecast_evaluate.py`、`tests/test_frameworks.py`
- `runs/phase2_features.jsonl`（本地生成，不入库）
- `reports/phase2_results.json`、`reports/phase2_mlp_*.pt`（入库）
- README 的 Phase 2 结果节、AGENTS 状态更新、`notes/failures.md` 异常记录
