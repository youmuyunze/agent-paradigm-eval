# MVP 核心预注册计划：只用可观测轨迹特征的早期失败预警与预测器跨范式迁移（原 Phase 2 编号）

> **MVP 定义**：项目目的必须满足——只用可观测轨迹特征做早期失败预警，并检验预测器能否跨 CoT / ReAct / Plan-and-Execute 迁移。三范式（CoT / ReAct / Plan）对照采样是数据底座，不是最终目的。
>
> 状态：2026-12-15 第二版协议已执行；主线结果见 `reports/phase2_results.json` 与 README 的“MVP 核心结果”节。受控独立重复采样补充协议见 `docs/REPEAT_PROTOCOL.md` 与 `reports/phase2_results_repeat_t07.json`；最终结论见 README。原则：只看可观测轨迹，不宣称原创，负结果如实记录。

## 数据来源与去重

- 来源：`runs/*.json`（Phase 1 的 run payload：`task_id`、`paradigm`、`timestamp`、`repeat`、`config`、`result`）。
- 去重：每个 `(task_id, paradigm)` 取 `timestamp` 最新的 payload；当前执行数据为基础 20 + hard 28 + extra 24 + extra2 32 = 104 条任务 × 3 范式 = 312 个 payload；旧 72 条结果归档 `reports/phase2_results_72.json`，旧 48 条结果归档 `reports/phase2_results_48.json`。
- 检查点行数：在线 5 个 + 离线 5 个检查点合计 1077 行（在线检查点只保留到达该步的 run，未到达不补造；离线回看每个 run 每个检查点一行，共 720 行）。详见 `reports/phase2_results.json` 的 `meta.n_rows`、`meta.checkpoints`。
- 标签：`label = 0 if result.success else 1`（即最终是否失败）；仅用于评估，绝不进入特征。
- 范式：`cot`、`react`、`plan`。
- 分桶：每行保留 `bucket`（`no_tool` / `one_lookup` / `code_fix`）；当前失败数见 `meta.bucket_counts`，报告和结果必须分桶说明，避免 CoT 任务桶效应污染结论。

## 检查点（prefix checkpoints）

对每个 run 的轨迹按步切分（每个 `thought` 或 `plan` 事件开启一步，之后附着的 `action` / `observation` / `answer` 归入该步）。

### 在线固定步检查点（主报告）

| checkpoint | 前缀步数 | 规则 |
|---|---:|---|
| `k1` | 1 | 只读取第 1 步之前的 trace |
| `k2` | 2 | 若 run 在第 2 步前已结束则该 run 不生成 k2 行（不补造） |
| `k3` | 3 | 同上 |
| `k4` | 4 | 同上 |
| `k6` | 6 | 同上 |

### 离线进度检查点（附录/回顾性诊断，非在线触发器）

| checkpoint | 前缀步数（总步数 T） |
|---|---|
| `first` | 1 |
| `p25` | ceil(0.25 × T)，至少 1 |
| `p50` | ceil(0.50 × T) |
| `p75` | ceil(0.75 × T) |
| `last` | T |

离线检查点使用最终长度，只做回顾性诊断，不作为在线部署触发器。`ALL_CHECKPOINTS = ONLINE_CHECKPOINTS + CHECKPOINTS`。

## 特征（仅可观测）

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

**主模型特征集（`PRIMARY_FEATURE_NAMES`, 9 维）**：排除结果邻近特征 `OUTCOME_ADJACENT_FEATURES = ("has_answer", "plan_parse_failed", "format_hint_count")`，即主模型的 9 维为：`progress_ratio, tokens_latest, tokens_cum, token_growth_ratio, n_tool_actions, repeat_action_rate, error_obs_rate, step_done_count, plan_step_count`。

- 上述 3 个结果邻近特征只在 `single_feature_auroc` 诊断与 rule 基线中出现，明确标注，不进入主模型；后续需做“全 12 维 vs 9 维”的并列消融/对照。
- 单独报告单特征 AUROC；规则基线固定为 `2*plan_parse_failed + format_hint_count + error_obs_rate + 0.5*repeat_action_rate + (0.5 if not has_answer else 0)`（这是已知含结果邻近项的基线，需与主模型分开看）。

数据集中每行保存：`task_id`、`paradigm`、`bucket`、`run_timestamp`、`checkpoint`、`checkpoint_kind`（`online`/`offline`）、`prefix_steps`、`total_steps`、`label`、`success`、`failure_label`、`features`。

## 模型与评估

### 同范式内（within-paradigm）

- 划分：**按 `task_id` 分组 5 折 GroupKFold（shuffle=True, seed=0）**，避免同一任务跨折泄漏；所有指标基于 out-of-fold 预测。
- 基线/模型：
  - `majority`：每折训练集正类比例。
  - `rule`：上述固定风险分（含结果邻近特征，作为诊断基线）。
  - `logistic`：StandardScaler + LogisticRegression(max_iter=1000)，使用 9 维主特征。
  - `mlp`：小型 PyTorch MLP（9→16→8→1，ReLU，Adam lr=0.01，150 epochs，seed=0），特征在模型内标准化。
- 指标：AUROC、AUPRC、10% FPR 下的 recall、Brier score；同时记录 n、n_positive、n_negative、状态。
- 按 `bucket` 分别输出失败数（`meta.bucket_counts`）和 `by_bucket` 的 k1/k6/last within 结果；解释结果必须指出 CoT 的桶效应。

### 跨范式迁移（cross-paradigm，全部源→目标方向，任务留出）

- 源范式与目标范式分别取 `{cot, react, plan}`，枚举所有有序且 `source != target` 的组合（共 6 个方向：`cot→react`、`cot→plan`、`react→cot`、`react→plan`、`plan→cot`、`plan→react`），每个检查点分别训练 `majority` / `logistic` / `mlp`（使用 9 维主特征），并直接预测目标范式对应 checkpoint 的行。
- **按 task_id 留出目标任务组**：将目标范式按 task_id 做 GroupKFold（5 折，shuffle=True，seed=0）；每一折中，先用“源范式中 task_id 不在本折目标测试任务组”的行训练，再预测本折目标测试任务组；记录每折源样本数、目标样本数、折内源类为单类时的警告与状态。这样避免评估“同一任务记忆”而非范式迁移。
- 每个结果记录 `source`、`target`、`checkpoint`、`model`、`task_held_out=True`、`n_source`、`n_target`、`n_positive_source`、`n_positive_target`、`n_classes_source`、`n_splits`、`fold_source_sizes`、`fold_target_sizes`、`fold_warnings`、`status` 与指标；结果结构为 `cross_paradigm[checkpoint][source][target][model]`。
- 不把跨范式结果表述为“已证明可行”或“已证明不可行”；当前 104 条任务下 CoT 69 失败、ReAct 12 失败、Plan 22 失败；源/目标正类仍偏少，且 k2 之后 CoT 无 rows，报告中明确标注源目标正类数量与状态，并仅作描述性 AUROC/AUPRC/recall。
- 扩题到 104 条后的观察：k1 上 CoT→Plan（logistic 0.729、MLP 0.703）、ReAct→CoT MLP 0.619、ReAct→Plan MLP 0.647、Plan→ReAct logistic 0.616/MLP 0.676 相对较高，但 CoT→ReAct logistic 0.369/MLP 0.523、Plan→CoT logistic 0.409/MLP 0.465 等接近随机或低于随机；不同方向/模型不一致，k2+ 仅剩 ReAct↔Plan 且目标正类 0–10、多数状态不足。结论仍为“证据不足/不稳定”，不能判定迁移可行或不可行；扩题 32 条只增加 ReAct 2 个/Plan 3 个失败正类，继续加简单题边际收益低，需按 m01716 检查更换路径。

### 判分敏感性

- 主标签保持任务定义的严格 exact 判分。
- `forecast/grade_sensitivity.py` 额外报告：把数值答案按数值相等（`Decimal`）比较时，哪些 run 标签翻转。当前 104 条中 74 条 exact 任务：
  - CoT：严格 35 成功，数值归一化仍 35，翻 0。
  - ReAct：严格 62 成功 → 数值归一化 70，翻 8（`h2-003` 42.5 vs 42.50、`h2-008` 178.8 vs 178.80、`x2-001` 100.3 vs 100.30、`x2-003` 32.5 vs 32.50、`x2-005` 85.0 vs 85.00、`x2-008` 19.8 vs 19.80、`y2-001` 81.0 vs 81.00、`y2-011` 25.0 vs 25.00）。
  - Plan：严格 52 成功 → 数值归一化 60，翻 8（同 8 条）。
- 输出见 `reports/grade_sensitivity.json`（旧 72 条版归档 `reports/grade_sensitivity_72.json`，旧 48 条版归档 `reports/grade_sensitivity_48.json`）；这 16 个格式伪影是明确限制，不作为“提高难度”的手段。

### 限制（预注册时已知）

- 104 条任务（基础 20 + hard 28 + extra 24 + extra2 32）、3 范式、每组合 1 次运行；样本仍小、指标方差大；所有结果是探索性。
- 在线检查点 k1–k6 只适用于能到达 k 步的 run；后期剩余样本和正类越来越少（ReAct k6 无失败，Plan k6 仅 2 个失败），指标不稳。
- `temperature=0` 下重复运行确定性，不能当独立样本；要增加独立样本需改变任务或引入受控随机性（需单独协议）。
- 中文任务集、固定 `deepseek-chat`、固定 `max_steps=12`，不能外推到其他模型/框架。
- 跨范式迁移目标正类仍少（ReAct 12 个失败、Plan 22 个失败），只能作为后续扩大样本的起点；不能判定迁移是否可行。
- CoT 失败集中在 one_lookup/code_fix 桶，单范式 CoT 指标含任务桶效应；分桶结果需与总体结果一起读。
- 扩题 32 条后 ReAct 失败仅 +2、Plan 仅 +3，继续加简单题无法有效推进目标；后续应停止该路径并改用更针对 ReAct/Plan 失败模式的难例或单列受控独立重复协议。

## 产出

- `forecast/features.py`、`forecast/dataset.py`、`forecast/evaluate.py`、`forecast/run_mvp.py`、`forecast/run_phase2.py`、`forecast/train.py`、`forecast/predict.py`、`forecast/grade_sensitivity.py`
- `tests/test_forecast_features.py`、`tests/test_forecast_evaluate.py`、`tests/test_forecast_protocol.py`、`tests/test_grade_sensitivity.py`、`tests/test_frameworks.py`
- `runs/phase2_features.jsonl` / `runs/phase2_features_expanded.jsonl` / `runs/phase2_features_v3.jsonl`（本地生成，不入库）
- `reports/phase2_results.json`、`reports/grade_sensitivity.json`、`reports/phase2_mlp_*.pt`（入库；旧 72 条版归档 `reports/phase2_results_72.json`、`reports/grade_sensitivity_72.json`；旧 48 条版归档 `reports/phase2_results_48.json`、`reports/grade_sensitivity_48.json`）
- README 的 MVP 核心结果节、AGENTS 状态更新、`notes/failures.md` 异常记录
