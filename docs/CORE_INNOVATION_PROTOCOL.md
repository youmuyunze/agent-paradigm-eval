# 核心创新预注册协议：可观测前缀失败预警的跨范式迁移审计

> 版本：2026-12-15。原则：只用可观测轨迹前缀；任务留出；双标签；先预注册后看结果；不宣称首次/原创/绝对不可能。
> 本协议冻结核心创新的问题、假设、主指标、实验与判定阈值。执行代码见 `forecast/run_core_innovation.py`，结果见 `reports/core_innovation_results.json`。

## 1. 核心问题

**RQ**：只用可观测轨迹前缀特征的早期失败预警预测器，能否从 CoT / ReAct / Plan-and-Execute 中的一个范式迁移到另一个范式（6 个有序源→目标方向）？

**核心创新定位**：不是提出新大模型或新范式，而是建立可复现的**跨范式迁移审计**：
1. 在线固定步前缀（k1/k2/k3/k4/k6），不用按最终长度回看的分数检查点作在线依据；
2. 任务留出的六方向迁移，区分 zero-shot 与目标侧校准迁移；
3. 数值归一化主标签 + 严格 exact 敏感性双轨；
4. 事件级可观测特征与不变性/特征族对照；
5. 统计不确定性（task-level bootstrap 95% CI、Holm 校正）与固定 10% FPR 决策价值诊断。

## 2. 数据与标签

- 任务集：`tasks/tasks.jsonl`、`tasks/hard_tasks.jsonl`、`tasks/extra_tasks.jsonl`、`tasks/extra2_tasks.jsonl`，共 104 条（no_tool 35? 以文件为准；三桶）。
- 运行：复用 `temperature=0.7`、repeats=2 的受控重复采样数据（每 `(task_id, paradigm, repeat)` 取最新 payload），不混入 temperature=0 主线；共 104 × 3 × 2 = 624 payload。已存在数据口径见 `docs/REPEAT_PROTOCOL.md`。
- **主标签（primary）**：`label = 0 if normalized_success else 1`。
  - `exact` 任务：`strict_success = normalize_exact(answer) == normalize_exact(expected)`；`normalized_success = strict_success or numeric_equal(answer, expected)`（Decimal 数值相等；只处理尾随零/数值等价，不改 expected）。
  - `pytest` 任务：沿用 runner 的判分结果。
- **敏感性标签（strict）**：payload 原 `result.success`，原样保留为 `label_strict`。报告严格 exact 与归一化两套标签，逐条列出翻转。
- 禁止特征使用 `success`/`failure_label`/`final answer`/隐藏状态/未来事件/最终轨迹长度。

## 3. 特征集（只取前缀）

- **F0**：现有 9 维 `PRIMARY_FEATURE_NAMES`（排除 `has_answer`、`plan_parse_failed`、`format_hint_count`，它们只在 rule/诊断中出现）。
- **F1**：F0 + 预注册事件级可观测特征 `EVENT_FEATURE_NAMES`：
  - `action_type_entropy`：工具 action 名称分布的香农熵（归一化可选；prefix 内）
  - `max_action_run_share`：最长连续相同 action content 长度 / max(1, n_actions)
  - `last_step_error_obs`：最后一步 observation 是否含 ERROR 标记
  - `tool_action_share`：非 finish action 数 / max(1, n_actions)
  - `obs_chars_mean`：observation 内容平均字符数
  - `thought_chars_mean`：thought/plan 内容平均字符数
- 所有事件特征只由 `prefix_steps` 内事件计算；缺失 observation/action 记 0。

## 4. 检查点与划分

- **在线检查点（主分析）**：`k1, k2, k3, k4, k6`；若 run 在第 k 步前结束则该检查点跳过，不补造。
- **离线回顾检查点**：`first/p25/p50/p75/last` 仅作敏感性附录，不进入主判定（按最终长度回看的泄漏风险见 `arXiv:2610.05572`）。
- 同范式内：按 `task_id` 5 折 `GroupKFold`（seed=0, shuffle=True），输出 OOF 预测；同一任务的所有 repeat 属于同一 group。
- 跨范式：6 个有序源→目标方向；对每个目标折，源范式训练行中剔除目标测试 task_id 集合（`task_held_out=True`）；预测目标范式测试任务组。
- **目标侧校准变体（E3）**：源模型在源训练行拟合后，在目标范式**非测试任务**行上拟合 Platt 校准（一维 logistic），再预测目标测试任务组；用于区分“表示不可迁移”与“仅阈值/校准失配”。测试任务永不参与训练/校准。

## 5. 模型与指标

- 模型：majority、rule、logistic（StandardScaler+LogisticRegression）、PyTorch MLP（9或15→16→8→1，150 epochs, seed=0）。
- 主指标：**AUPRC lift = AUPRC − failure prevalence**、**recall@10%FPR**；AUROC、Brier、ECE 为次要。
- 统计：按 `task_id` 分组 bootstrap（200 次，seed=0）给主指标 95% CI；跨方向/检查点/特征集做 Holm 校正。
- 迁移差距：`cross − within`（同范式同检查点同模型）。
- **决策价值诊断（E5）**：OOF 分数在 10% FPR 约束下取最大召回阈值，报告精确率/FPR/召回/在真实失败上的平均提前步数（`total_steps - prefix_steps`）；阈值在 OOF 上诊断性选取，标注为 exploratory，不冒充部署阈值。

## 6. 实验矩阵

- E1：同范式内，F0/F1，k1/k2/k3/k4/k6，majority/rule/logistic/MLP，OOF + bootstrap CI。
- E2：6 方向 zero-shot 任务留出迁移，F0/F1，k1/k2/k3/k4/k6，logistic/MLP（+majority 对照），OOF + bootstrap CI。
- E3：目标侧 Platt 校准迁移，与 E2 同网格，报告校准前后差距。
- E4：特征集 F0 vs F1 对照；特征族/单特征方向一致性（`single_feature_auroc`）。
- E5：固定 10% FPR 决策价值诊断（同范式 k1 主模型 + 跨范式 k1 代表）。
- E6：标签敏感性（normalized 主标签 vs strict exact）。

## 7. 判定阈值（预注册）

- 一个跨范式方向/检查点/特征集判定为“有可迁移信号”当且仅当：
  1. 任务留出目标集 `AUPRC lift ≥ 0.05` 且 `recall@10%FPR ≥ 0.20`（OOF，n_positive_target ≥ 10）；
  2. 对应 task-level bootstrap 95% CI 的下界 > 0（对 AUPRC lift）或 recall@10%FPR 下界 > 0.10；
  3. 相对同范式自身 OOF 的差距有预注册比较（方向级 ΔAUROC/ΔAUPRC lift 并做 Holm 校正），不能只靠单个有利格子。
- **整体结论**：
  - 支持迁移：≥4/6 个方向在至少一个主检查点/主特征集满足“有可迁移信号”，且经 Holm 后仍显著；
  - 不支持：≤1/6 个方向满足，且所有达标方向在敏感性分析（strict 标签/leave-one-repeat-out/特征集）中不能稳定保持；
  - 证据不足：2–3/6 个方向或 CI 过宽、正类不足、结果依赖标签口径。
- 不把“不支持”表述为“数学上证明不可能”；不把“未发现直接同题工作”表述为“首次/原创”。

## 8. 停止与换路径

若连续两轮核心实验不能增加可判定性（正类不足、CI 过宽、各方向接近随机、且 F1/校准/标签敏感性均无变化）：
1. 停止当前路径并写 `notes/failures.md`；
2. 只从预先授权的一项替代路径中选择：A 事件级/序列表征；B 目标侧校准；C 第二模型复现；
3. 说明为什么该替代直接推进核心问题，不得静默换题或做核心无关工作。

## 9. 本轮实现与交付

- 代码：`forecast/core_labels.py`（双标签）、`forecast/features.py`（事件级特征 F1）、`forecast/evaluate.py`（AUPRC lift、predictions、目标校准）、`forecast/core_eval.py`（bootstrap CI、决策诊断）、`forecast/run_core_innovation.py`（核心 CLI）；测试 `tests/test_core_innovation.py`。
- 产物：`reports/core_innovation_results.json`、`reports/CORE_INNOVATION_REPORT.md`、README 核心创新节；更新 AGENTS/notes；`python -m pytest -q`；commit/push。
