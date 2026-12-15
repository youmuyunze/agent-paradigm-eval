# 受控独立重复采样协议（temperature > 0）

状态：2026-12-15 预注册并执行完成；用于在 104 条任务上增加 ReAct / Plan 的独立失败样本；与主线 temperature=0 结果分表报告，绝不混用。

## 执行结果（2026-12-15）

- 实际完成 624 个 run（104 条 × 3 范式 × 2 repeats，`config.temperature≈0.7`；`runs/` 不入库）。
- 采样成功/失败：CoT 73/208（失败 135：wrong_answer=100, format_error=35）；ReAct 186/208（失败 22：wrong_answer=22）；Plan 166/208（失败 42：plan_parse_error=21, wrong_answer=21）。
- 结果：`reports/phase2_results_repeat_t07.json`（624 payload → 4672 行前缀样本；在线 k1/k2/k3/k4/k6 + 离线附录；同范式 task 分组 CV；跨范式 6 方向 task-held-out）。
- 同范式 k1（AUROC/AUPRC/recall@10%FPR）：CoT rule .630/.740/.259、logistic .682/.732/.037、MLP .727/.760/.178；ReAct rule .640/.145/.045、logistic .610/.168/.273、MLP .609/.157/.091；Plan rule .750/.601/.500、logistic .678/.629/.524、MLP .832/.721/.571。Plan k2/k3 MLP AUROC .787/.783（AUPRC .488/.446），ReAct k3 后仅剩 4/1/0 个正类。
- 跨范式 k1：除 CoT→Plan logistic 0.703 / AUPRC 0.621 / recall@10%FPR 0.500 外，其余方向 logistic/MLP AUROC 均约 0.30–0.61（多数接近随机或反转）；MLP CoT→Plan 0.605、ReAct→CoT 0.568、Plan→ReAct 0.506 等，无一致方向/模型/检查点优势；k2 后仅 ReAct↔Plan 有行且约 0.43–0.50。
- 判分敏感性：`reports/grade_sensitivity_repeat_t07.json`；exact 任务每范式 148 个 run，CoT 73→73（0 翻）、ReAct 126→142（16 翻）、Plan 109→125（16 翻），共 32 条尾随零格式翻转；主结果仍用严格 exact。
- 结论：在该任务分布、模型、提示与预算下，**不支持“预测器能跨 CoT/ReAct/Plan 稳定迁移”**（支持/不可行证据导向；不宣称原创，也不声称数学上绝对不可能）；同范式 CoT/Plan 有弱到中等早期预警信号、ReAct 仍弱。限制：temperature=0.7 repeats 非完全独立、单模型单 endpoint、任务桶效应未消除、无显著性检验。

## 目的

104 条任务 × 1 次（temperature=0）下失败正类为 CoT 69/104、ReAct 12/104、Plan 22/104。ReAct/Plan 正类太少，无法稳定评估早期失败预警和跨范式迁移。继续堆普通题边际收益下降，因此改用**同一题集、同一模型、同一工具、同一判分下的独立随机重复采样**补充样本。

## 预注册参数

- 任务集：`tasks/all_tasks_v3.jsonl`（104 条：no_tool 39 / one_lookup 35 / code_fix 30）。
- 范式：CoT / ReAct / Plan-and-Execute（裸实现）。
- 模型：`deepseek-chat`，`base_url=https://api.deepseek.com`，`max_steps=12`。
- 采样：`temperature=0.7`，`--repeat 2`（每个 task × paradigm 2 次独立调用），共 104 × 3 × 2 = 624 个 run。
- 判分：沿用现有独立判分（exact 严格匹配 / pytest），不另调模型自评。
- 文件标识：payload 的 `config.temperature` 为 0.7，`repeat` 为 1/2；与 temperature=0 的 312 个 payload 按 `config.temperature` 严格分离。

## 评估口径

- 数据集：只取 `config.temperature ≈ 0.7` 的 payload；每个 `(task_id, paradigm, repeat)` 取最新一份；`forecast.load_payloads_with_repeats` 实现。
- 特征与检查点：与 `docs/PHASE2_PLAN.md` 第二版协议一致——9 维纯前缀特征；在线 k1/k2/k3/k4/k6；离线 first/p25/p50/p75/last 只作回顾附录。
- 同范式：按 `task_id` 分组 5 折 GroupKFold，同一任务的 repeats 不跨折。
- 跨范式：全部 6 个源→目标方向；按 `task_id` 留出目标任务组（repeats 同组），源范式训练时剔除目标任务。
- 指标：AUROC / AUPRC / recall@10%FPR，并同时报告正类数量；结果单独写到 `reports/phase2_results_repeat_t07.json`（不覆盖主线 `reports/phase2_results.json`）。
- 判分敏感性：若时间允许，另用数值归一化判分重算 sensitivity，单独写 `reports/grade_sensitivity_repeat_t07.json`。

## 预注册解释规则

- 若重复采样后 ReAct/Plan 的失败正类显著增加（目标：每个范式 ≥30 个失败样本，且任务组数足够），再做最终判定；
- 若正类仍不足或迁移信号仍随检查点/方向大幅波动，报告“在当前任务分布、模型、预算下不可判定/不支持稳定迁移”的明确证据，不宣称正结果；
- temperature=0 的确定性重复不能当独立样本；本协议的结果也不与 temperature=0 基线合并样本量。

## 复现

```powershell
python -m eval.run --tasks tasks/all_tasks_v3.jsonl --paradigms cot,react,plan --repeat 2 --temperature 0.7 > runs/repeat_t07.log 2>&1
python -m forecast.run_mvp --runs-dir runs --all-repeats --temperature 0.7 --dataset-out runs/phase2_features_repeat_t07.jsonl --out reports/phase2_results_repeat_t07.json
```
