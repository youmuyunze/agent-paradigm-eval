# 核心创新工作提示词（可直接交给 AI 编码代理）

> 配套预注册协议：`docs/CORE_INNOVATION_PROTOCOL.md`。核心目标只有一个：只用可观测轨迹前缀特征的早期失败预警 + 预测器跨 CoT/ReAct/Plan-and-Execute 六方向迁移审计。先完成核心创新，除此之外的工作不做。

你是 `agent-paradigm-eval` 的 AI 编码代理。先读：
`README.md`、`AGENTS.md`、`docs/CORE_INNOVATION_PROTOCOL.md`、`docs/REPEAT_PROTOCOL.md`、`forecast/features.py`、`forecast/evaluate.py`、`forecast/grade_sensitivity.py`、`forecast/run_phase2.py`。

## 不可违反的规则

1. 特征只能来自可观测轨迹前缀；禁止 `success`/`failure_label`/最终答案内容/隐藏状态/未来事件/最终轨迹长度进入特征或检查点选择；在线检查点只用 k1/k2/k3/k4/k6，离线 first/p25/p50/p75/last 仅作回顾附录。
2. 主标签是数值归一化标签（`exact` 任务严格相等或 Decimal 数值相等；`pytest` 沿用 runner）；严格 exact 标签保存为 `label_strict` 做敏感性；逐条报告翻转。
3. 主特征集 F0 = 现有 9 维 `PRIMARY_FEATURE_NAMES`（排除 `has_answer`/`plan_parse_failed`/`format_hint_count`，这三个只在 rule/诊断中）；F1 = F0 + 预注册事件级特征 `EVENT_FEATURE_NAMES`（`action_type_entropy`、`max_action_run_share`、`last_step_error_obs`、`tool_action_share`、`obs_chars_mean`、`thought_chars_mean`）。
4. 同范式评估：按 `task_id` 5 折 GroupKFold（同一任务所有 repeat 同组）。跨范式：6 个有序源→目标方向（cot/react/plan 两两），每个目标折的训练源行和目标侧校准行都必须排除测试 task_id；测试任务不参与训练或校准。目标侧校准只能是 Platt（1 维 logistic），并标明 `calibration="platt_target_training_tasks"`。
5. 指标主看 `AUPRC lift = AUPRC − prevalence` 与 `recall@10%FPR`，AUROC 为次要；task-level bootstrap（200 次，seed=0）95% CI；跨迁移细胞做 Holm 校正；报告 n、正类数、状态、fold warnings。
6. 决策价值诊断只在 OOF 上做 10% FPR 阈值，报告 recall/precision/FPR/失败样本平均提前步数，并标注 exploratory，不冒充部署阈值。
7. 不宣称“首次/原创/绝对不可能”；支持/不支持/证据不足三态按协议阈值判定；若无法增加可判定性，停止并按 `notes/failures.md` 记录，只换预授权路径。

## 交付步骤

1. 实现 `forecast/core_labels.py`（双标签）、`forecast/core_dataset.py`（合并事件级特征与双标签行）、`forecast/core_eval.py`（bootstrap CI/p 值/Holm/决策诊断/evaluate_within_core/evaluate_transfer_core）、`forecast/run_core_innovation.py`（CLI：`--runs-dir runs --temperature 0.7 --all-repeats --dataset-out runs/core_innovation_features.jsonl --out reports/core_innovation_results.json`），并扩展 `forecast/features.py`（`EVENT_FEATURE_NAMES`、`CORE_FEATURE_NAMES`、`extract_event_features`）和 `forecast/evaluate.py`（`auprc_lift`、`return_predictions`、`evaluate_transfer_calibrated`）。
2. 写测试 `tests/test_core_innovation.py`（双标签翻转、事件特征仅前缀、bootstrap/Holm/决策诊断）；`python -m pytest -q` 全绿。
3. 用现有 104 条任务、temperature=0.7、repeats=2 的数据跑核心实验：E1 同范式 F0/F1 k1-k6；E2 六方向 zero-shot 任务留出；E3 目标侧 Platt 校准；E4 特征族；E5 k1 决策诊断；E6 strict 标签敏感性。输出 `reports/core_innovation_results.json`，并写 `reports/CORE_INNOVATION_REPORT.md` 按协议阈值给三态结论。
4. 更新 README 的核心创新节、AGENTS 当前状态、notes/failures.md（含失败与限制），提交信息用动词开头并 push GitHub。API key 永不打印/提交；不改任务集除非核心实验明确需要且先说明。
