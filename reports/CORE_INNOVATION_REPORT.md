# 核心创新报告：可观测前缀失败预警的跨范式迁移审计

日期：2026-12-15。配套协议：`docs/CORE_INNOVATION_PROTOCOL.md`；工作提示词：`docs/CORE_INNOVATION_PROMPT.md`；完整数字：`reports/core_innovation_results.json`。

## 1. 这次做了什么

按预注册协议，在已有 104 条任务 × 3 范式 × 2 repeats（temperature=0.7）的 624 个 payload 上，做了六类核心实验：

- **E1 同范式预警**：F0（9 维纯前缀主特征）/ F1（F0 + 6 维事件级可观测特征），在线 k1/k2/k3/k4/k6，5 折 task_id 分组 CV，OOF。
- **E2 六方向 zero-shot 任务留出迁移**：CoT / ReAct / Plan 两两（6 方向），目标折测试任务从源训练集剔除，目标测试任务不参与训练。
- **E3 目标侧校准迁移**：在目标范式非测试任务上做 Platt 校准（一维 logistic），再预测目标测试任务组。
- **E4 特征集对照**：F0 vs F1；报告单特征 AUROC。
- **E5 决策价值诊断**：在 OOF 上按 10% FPR 约束取阈值，报告 recall/precision/FPR 与失败样本平均提前步数（探索性，不是部署策略）。
- **E6 双标签**：主标签为数值归一化 exact（42.5 = 42.50）+ pytest 结果；严格 exact 保存在 `label_strict`，作为敏感性。

## 2. 标签与数据

- payload：624；prefix 行：4672。
- 翻转（strict 失败 → normalized 成功）：共 32 条。CoT 0/208；ReAct 16/208（严格失败 22 → 归一化失败 6）；Plan 16/208（严格失败 42 → 归一化失败 26）。
- 这说明之前严格 exact 下 ReAct/Plan 的“失败”有相当部分是尾随零格式差异；归一化后 ReAct 正类只剩 6/208，**标签口径本身强烈影响结论**，必须双轨报告。

## 3. E1 同范式内（F1 主特征集，k1 摘要；F0 对照）

每格 AUROC / AUPRC lift / recall@10%FPR（AUPRC lift = AUPRC − prevalence）：

| 范式 | k1 n / pos | rule | logistic | MLP | F0 MLP（对照） |
|---|---|---|---|---|---|
| CoT | 208 / 135 | 0.630 / 0.091 / 0.259 | 0.742 / 0.109 / 0.037 | **0.961 / 0.329 / 0.852** | 0.727 / 0.111 / 0.178 |
| ReAct | 208 / 6 | 0.484 / 0.035 / 0.167 | 0.342 / 0.158 / 0.167 | 0.268 / 0.033 / 0.167 | 0.112 / -0.010 / 0.000 |
| Plan | 208 / 26 | 0.904 / 0.707 / 0.808 | 0.938 / 0.739 / 0.808 | **0.967 / 0.771 / 0.846** | 0.966 / 0.768 / 0.846 |

- CoT k1 上事件级 F1 把 MLP 的 AUPRC lift 从 0.111 提到 0.329、recall@10%FPR 从 0.178 提到 0.852、AUROC 从 0.727 提到 0.961，是本次最明显的同范式提升；但 CoT 只有 1 步，且任务桶/提示效应仍在，不能当作纯范式证据。
- Plan k1 在 F0 与 F1 上都强（MLP AUPRC lift 0.768→0.771），F1 增益很小；ReAct 归一化后仅 6 个正类，k1 指标弱且 k2 只有 3 个正类，k3–k6 正类为 0，无法评估。
- 其他在线检查点：CoT 无 k2+ 行（1 步结束）；ReAct k2 n=130/pos=3（F1 logistic 0.904/0.337/0.667，但正类 3 个，仅探索）；Plan k2–k6 正类 5/5/5/3，F1 MLP AUPRC lift 0.026/0.019/0.029/0.024，基本接近随机。

## 4. E2 六方向 zero-shot 任务留出迁移（k1，logistic / MLP）

每格 AUPRC lift（括号为 95% bootstrap CI 与 Holm 校正后 p）：

| 源→目标 | 目标正类 | F0 logistic | F0 MLP | F1 logistic | F1 MLP |
|---|---:|---|---|---|---|
| CoT→ReAct | 6 | 0.049 (−0.007, 0.267) | 0.009 | 0.051 | −0.002 |
| CoT→Plan | 26 | **0.695 (0.517, 0.817)**, p=.005, Holm=.428 | 0.118 | **0.672 (0.486, 0.805)**, p=.005, Holm=.428 | 0.112 |
| ReAct→CoT | 135 | −0.082 | 0.060 | −0.116 | 0.064 |
| ReAct→Plan | 26 | **0.632 (0.454, 0.781)**, p=.005 | 0.016 | −0.007 | −0.036 |
| Plan→CoT | 135 | −0.140 | −0.118 | −0.128 | −0.114 |
| Plan→ReAct | 6 | 0.198 | 0.074 | 0.173 | 0.096 |

- 只有 **CoT→Plan（logistic）** 在 F0 和 F1 下都保持正向 AUPRC lift（0.695 / 0.672，recall@10%FPR 约 0.77–0.81），CI 下界 >0，p=.005；但 86 个跨迁移细胞 Holm 校正后 p=.428，**未通过多重校正**。
- **ReAct→Plan（logistic, F0）** 点估计强（lift 0.632，recall 0.692），但 F1 下变成 −0.007，不稳定。
- 其余方向：CoT→ReAct、ReAct→CoT、Plan→CoT、Plan→ReAct 的 F0/F1 点估计要么接近 0、要么为负；Plan→ReAct 目标仅 6 个正类，指标不稳定。
- k2 之后仅 ReAct↔Plan 有行，且目标正类 ≤21，结果不稳定；k3–k6 目标正类 0–3，无法评价。

## 5. E3 目标侧校准

- 对 CoT→Plan logistic，F0 校准后 AUPRC lift 0.695→0.649、recall 0.808→0.769；F1 校准后 lift 0.672→0.452、recall 0.769→0.615（变差）。
- 对 ReAct→Plan logistic，F0 校准 lift 0.632→0.724、recall 0.692→0.808（略有改善），但 F1 校准后仅 0.016/−0.001，仍没有一致改善。
- 其他方向校准后多数仍接近随机/负值（如 CoT→ReAct 校准后 lift −0.007，Plan→CoT 校准后 0.025）。
- 结论：目标侧 Platt 校准**没有统一救回跨范式迁移**；个别 F0 格子变好但换特征集/方向就不成立。

## 6. E5 决策价值诊断（F1 k1，OOF）

- 同范式 CoT MLP：FPR 0.082、recall 0.852、precision 0.950；Plan MLP：FPR 0.060、recall 0.846、precision 0.667；ReAct 仅 recall 0.167（1 个正类）。平均提前步数很小（CoT 0；Plan 0.27；ReAct 1.0），说明即使能预警，**早期提前量在当前任务上很有限**。
- 跨范式 CoT→Plan logistic：FPR 0.011、recall 0.769、precision 0.909，但同样平均提前步数 0（Plan 失败多在首步可识别，或首发即结尾）；其余跨方向 recall 多为 0–0.33。
- 注意：这里是 OOF 分数上的诊断性阈值（非训练折内选定），可能偏乐观，不能当作可部署策略。

## 7. 按预注册阈值的判定

协议要求：一个方向在至少一个主检查点/特征集满足 AUPRC lift ≥0.05、recall@10%FPR ≥0.20、目标正类 ≥10、bootstrap CI 下界 >0，并且相对同范式自身有 Holm 校正的差距证据；整体：≥4/6 方向满足=支持迁移，≤1/6 且不稳定=不支持迁移，2–3/6 或 CI 过宽/依赖口径=证据不足。

- 满足点估计条件（n_pos≥10、lift≥0.05、recall≥0.20、CI 下界 >0）的方向：**CoT→Plan（F0/F1 logistic）与 ReAct→Plan（F0 logistic）**，共 2/6；但均未通过 86 个跨迁移细胞的 Holm 校正（p_holm=.428），且 ReAct→Plan 在 F1 下消失。
- 因此整体判定：**证据不足，偏向不支持稳定跨范式迁移**（按协议 2–3/6 方向为证据不足；不能宣称“迁移可行”，也不能宣称“绝对不可能”）。
- 同范式内：CoT k1（F1 MLP）与 Plan k1 有较强预警信号，ReAct 因归一化后仅 6 个失败正类而不可评估；F1 事件级特征显著提升 CoT，但 Plan 基本不变。

## 8. 限制

- 单模型 `deepseek-chat`、单 endpoint；104 条任务 × 2 repeats（temperature=0.7）不是完全独立样本；无固定 seed。
- 主标签归一化后 ReAct 仅 6 个失败、Plan 26 个失败，正类少导致 CI 宽、多个检查点无正类；任务桶/提示/框架混淆未消除。
- 归一化规则只处理数值等价，非数值 exact 任务仍按严格字符串；32 条翻转已逐条记录在结果 JSON。
- OOF 决策诊断的阈值是诊断性选择；没有做跨折阈值部署测试。
- 不宣称首次/原创/绝对不可能；这是限定任务分布、模型、提示与预算下的预注册审计。

## 9. 复现

```powershell
python -m forecast.run_core_innovation --runs-dir runs --temperature 0.7 --dataset-out runs/core_innovation_features.jsonl --out reports/core_innovation_results.json
python -m pytest -q
```
