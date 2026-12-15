# Agent 早期失败预警与跨范式迁移（agent-paradigm-eval）

> **MVP 核心（项目目的）**：只用可观测轨迹特征做早期失败预警，并检验预测器能否跨 CoT / ReAct / Plan-and-Execute 迁移。
>
> 三范式（CoT / ReAct / Plan-and-Execute）对照采样只是生成 trace 与失败标签的数据底座，不是最终目的。

## 要回答的问题（MVP 核心）

1. 只用可观测轨迹前缀特征（不看隐藏状态、不看最终 `success`/`failure_label`、不看未来事件），能否在轨迹中途预警最终失败？
2. 在一个范式上训练好的预测器，直接用于另一个范式时性能掉多少？CoT / ReAct / Plan-and-Execute 两两组合的 6 个源→目标方向里，哪些有迁移信号、哪些没有？
3. 最简核心功能能否端到端运行：特征抽取 → 同范式/跨范式评估 → 可保存加载的预测器与命令行复现？

**假设（可证伪）：**

- H1：只用可观测前缀特征能获得高于随机的失败预警信号，但样本很少时不稳定。
- H2：不同范式的失败前兆不同（Plan 的计划解析失败更直接；ReAct 依赖循环/工具错误等更弱、更晚的信号）。
- H3：在一个范式上训练的预测器直接迁移到另一种范式通常会掉点，但可能保留部分信号。

## 依据

- Select-then-Solve（arXiv:2604.06753）在 4 个模型 × 10 个基准上跑了约 18,000 次：没有单一范式占优，oracle 选择比最佳固定范式平均高 17.1pp。
- 但它只做任务级“选哪个范式”，没有回答“轨迹中途能否用可观测特征预警失败、预测器能否跨范式迁移”。本项目把这两个问题作为 MVP 核心，并保留三范式对照作为数据底座。

## 方法（固定变量）

- 模型：deepseek-chat，主线 temperature=0；受控独立重复采样协议 temperature=0.7，两者严格分表、不混用。
- 任务集：基础 20 条 + 硬题扩展 28 条 + extra 24 条 + extra2 32 条 = 104 条，三桶（见 `tasks/README.md`）。
- 工具：`read_file` / `list_dir` / `write_file` / `run_test`，三种范式共用同一套。
- 上限：每任务 `max_steps=12`、token 预算一致。
- 判分：脚本自动判分，不用模型自评。
- 记录：每次 run 的完整 trace 存 JSON。

## MVP 核心功能（最简必需范围）

1. **特征**：`forecast/features.py` 从 trace 前缀抽 12 维可观测特征，其中主模型只用 9 维纯前缀特征（`PRIMARY_FEATURE_NAMES`），排除 `has_answer`、`plan_parse_failed`、`format_hint_count` 三个结果邻近特征（仅保留在诊断/rule 基线）；不读 `success`/`failure_label`/最终答案/隐藏状态。
2. **同范式内早期失败预警**：在线固定步检查点 `k1 / k2 / k3 / k4 / k6`（未到该步的 run 跳过），离线 `first / p25 / p50 / p75 / last` 仅作回顾附录；按 `task_id` 分组的 5 折 GroupKFold 评估 majority / rule / logistic / PyTorch MLP，输出 AUROC、AUPRC、recall@10%FPR。
3. **跨范式迁移**：以 CoT / ReAct / Plan-and-Execute 的每个范式为源，预测另外两个目标（共 6 个有序源→目标方向），按 `task_id` 留出目标任务组（`task_held_out=True`），记录源/目标正类数与指标。
4. **可加载预测器**：`forecast/train.py` 训练保存 PyTorch MLP artifact；`forecast/predict.py` 加载 artifact 对单条 payload 前缀输出风险分。
5. **一条命令可运行**：`python -m forecast.run_mvp --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json`（`forecast.run_phase2` 为历史同名入口）。

## 指标

| 指标 | 说明 |
|---|---|
| success_rate | 成功数 / 该范式任务总数 |
| avg_total_tokens | 平均总 token |
| avg_cost | 按定价估算的花费 |
| avg_wall_seconds | 平均墙钟耗时 |
| avg_steps | 平均步数 |
| failure_label 分布 | 失败类型的计数（见 docs/paradigm-spec.md） |

## 数据底座结果 A（基础 20 条任务 × 3 范式 × 1 次）

运行时间：2026-12-15；模型 `deepseek-chat`，`temperature=0`，`max_steps=12`，每个组合跑 1 次；原始 trace 在本地 `runs/`（不入库）。

| 范式 | n | success_rate | avg_total_tokens | avg_wall_seconds | avg_steps | failure_label 分布 |
|---|---:|---:|---:|---:|---:|---|
| CoT | 20 | 0.350 | 144.9 | 0.499 | 1.00 | success=7, wrong_answer=8, format_error=5 |
| ReAct | 20 | 0.950 | 933.1 | 1.447 | 2.95 | success=19, wrong_answer=1 |
| Plan-and-Execute | 20 | 0.950 | 3710.2 | 3.287 | 6.70 | success=19, plan_parse_error=1 |

按桶 success（成功数 / 条数）：

| 桶 | 条数 | CoT | ReAct | Plan-and-Execute |
|---|---:|---:|---:|---:|
| no_tool | 7 | 7/7 | 6/7 | 6/7 |
| one_lookup | 7 | 0/7 | 7/7 | 7/7 |
| code_fix | 6 | 0/6 | 6/6 | 6/6 |

观察（单次运行、20 条任务，不作统计结论）：
- CoT 在 `no_tool` 7/7 且平均 187.7 token；在需要工具的 `one_lookup` / `code_fix` 全部失败（13/13），符合 H3；另有 5 条因未输出 `FINAL` 记 `format_error`。
- ReAct 19/20，唯一失败是 `b1-007` 的算术错误（答 9.6，期望 8）；平均 token 933.1。
- Plan-and-Execute 19/20，唯一失败是 `b1-005` 的 `plan_parse_error`（planner 直接输出 `27` 而非 JSON 计划）；平均 token 3710.2，约为 ReAct 的 4 倍。
- 6 条 `code_fix` 上 Plan 全部成功但平均用满 12 步（`avg_steps=12.00`、平均 8438.8 token），而 ReAct 平均 6.33 步、2299.3 token；本设置下 H2“Plan 更省 token”未得到支持。

## 数据底座结果 B（48 条任务：基础 20 + hard 28，2026-12-15）

为给 MVP 核心（早期失败预警与迁移）增加失败正类样本，新增 28 条更难的题（`tasks/hard_tasks.jsonl`，由 `scripts/build_hard_tasks.py` 生成；合并为 `tasks/all_tasks.jsonl` 48 条）。三范式共用同一 runner，仍为 1 次/组合，原始 trace 在本地 `runs/`。

| 范式 | n | success_rate | avg_total_tokens | avg_wall_seconds | avg_steps | failure_label 分布 |
|---|---:|---:|---:|---:|---:|---|
| CoT | 48 | 0.354 | 170.5 | 0.656 | 1.00 | success=17, wrong_answer=21, format_error=10 |
| ReAct | 48 | 0.896 | 1081.2 | 1.895 | 2.85 | success=43, wrong_answer=5 |
| Plan-and-Execute | 48 | 0.792 | 3832.3 | 4.311 | 6.12 | success=38, plan_parse_error=5, wrong_answer=5 |

按桶 success（成功数 / 条数）：

| 桶 | 条数 | CoT | ReAct | Plan-and-Execute |
|---|---:|---:|---:|---:|
| no_tool | 19 | 17/19 | 18/19 | 13/19 |
| one_lookup | 15 | 0/15 | 11/15 | 11/15 |
| code_fix | 14 | 0/14 | 14/14 | 14/14 |

观察（单次运行、48 条任务，不作统计结论）：
- CoT 只在 `no_tool` 有效（17/19），工具题全部失败；10 条 `format_error`、21 条 `wrong_answer`。
- ReAct 5 个失败：`b1-007` 算错（9.6 vs 8）、`h2-002` 数错（6 vs 8）、`h2-005` 数错（12 vs 11）、`h2-003`（42.5 vs 42.50）、`h2-008`（178.8 vs 178.80）。后两条属于严格 exact 判分下的尾随零格式差异，不是数值算错；提示词明确要求保留两位小数。
- Plan 10 个失败：5 个 `plan_parse_error`（b1-005、h1-005、h1-006、h1-008、h1-010），5 个 `wrong_answer`（h1-004 答 46；h2-001 答 730.0 vs 552.25；h2-002 答 6；h2-003 答 42.5；h2-008 答 178.8）。其中 h2-003/h2-008 同样是尾随零问题。
- 加入 hard 题后，Plan 成功率低于 ReAct（38/48 vs 43/48），token 仍远高于 ReAct（3832.3 vs 1081.2），H2 仍未得到支持；两范式 code_fix 均 14/14，但 one_lookup 上各有 4 条失败。

## 数据底座结果 C（72 条任务：基础 20 + hard 28 + extra 24，2026-12-15）

为继续增加 ReAct / Plan 的失败正类，追加 24 条 extra 任务（`tasks/extra_tasks.jsonl`，由 `scripts/build_extra_tasks.py` 生成；合并集 `tasks/all_tasks_expanded.jsonl` 共 72 条）。沿用同一 runner、1 次/组合；原始 trace 在本地 `runs/`。

| 范式 | n | success_rate | avg_total_tokens | avg_wall_seconds | avg_steps | failure_label 分布 |
|---|---:|---:|---:|---:|---:|---|
| CoT | 72 | 0.333 | 161.6 | 0.621 | 1.00 | success=24, wrong_answer=32, format_error=16 |
| ReAct | 72 | 0.861 | 1090.4 | 1.883 | 2.96 | success=62, wrong_answer=10 |
| Plan-and-Execute | 72 | 0.736 | 3924.4 | 4.204 | 6.28 | success=53, plan_parse_error=9, wrong_answer=10 |

按桶 success（成功数 / 条数）：

| 桶 | 条数 | CoT | ReAct | Plan-and-Execute |
|---|---:|---:|---:|---:|
| no_tool | 27 | 24/27 | 25/27 | 17/27 |
| one_lookup | 23 | 0/23 | 15/23 | 14/23 |
| code_fix | 22 | 0/22 | 22/22 | 22/22 |

观察（单次运行、72 条任务，不作统计结论）：
- 新增 extra 24 条单独结果：CoT 7/24；ReAct 19/24（5 个 wrong_answer：x1-007 答 657；x2-001 / x2-003 / x2-005 / x2-008 为尾随零格式差异）；Plan 15/24（4 个 plan_parse_error：x1-002 / x1-004 / x1-005 / x1-006；5 个 wrong_answer：x2-001 / x2-003 / x2-004 答 0 / x2-005 / x2-008，其中 4 个为尾随零格式差异）。
- 扩到 72 条后，三范式失败数：CoT 48/72；ReAct 10/72（从 5 增至 10）；Plan 19/72（从 10 增至 19）。CoT 的失败仍主要来自无工具桶（no_tool 仅 3/27 失败）。

## 数据底座结果 D（104 条任务：基础 20 + hard 28 + extra 24 + extra2 32，2026-12-15）

继续追加 32 条 extra2 任务（`tasks/extra2_tasks.jsonl`，由 `scripts/build_extra2_tasks.py` 生成；合并集 `tasks/all_tasks_v3.jsonl` 共 104 条）。沿用同一 runner、1 次/组合；原始 trace 在本地 `runs/`。

| 范式 | n | success_rate | avg_total_tokens | avg_wall_seconds | avg_steps | failure_label 分布 |
|---|---:|---:|---:|---:|---:|---|
| CoT | 104 | 0.337 | 149.8 | 0.573 | 1.00 | success=35, wrong_answer=47, format_error=22 |
| ReAct | 104 | 0.885 | 1021.5 | 1.778 | 2.90 | success=92, wrong_answer=12 |
| Plan-and-Execute | 104 | 0.788 | 3760.2 | 3.996 | 6.29 | success=82, plan_parse_error=10, wrong_answer=12 |

按桶 success（成功数 / 条数）：

| 桶 | 条数 | CoT | ReAct | Plan-and-Execute |
|---|---:|---:|---:|---:|
| no_tool | 39 | 35/39 | 37/39 | 28/39 |
| one_lookup | 35 | 0/35 | 25/35 | 24/35 |
| code_fix | 30 | 0/30 | 30/30 | 30/30 |

- 新增 extra2 单独结果：CoT 11/32（0.344，123.3 tokens / 0.466s / 1.00 steps），ReAct 30/32（0.938，866.7 / 1.542 / 2.78），Plan 29/32（0.906，3390.5 / 3.529 / 6.31）。extra2 失败：ReAct `y2-001` 答 81.0 vs 81.00、`y2-011` 答 25.0 vs 25.00；Plan `y1-004` plan_parse_error、`y2-001`/`y2-011` 尾随零格式。
- 104 条失败正类：CoT 69/104、ReAct 12/104、Plan 22/104；与 72 条相比 ReAct 仅 +2、Plan 仅 +3。继续加简单题扩样本的边际收益下降，下一步需要更针对 ReAct/Plan 失败模式的难例，或停止检查更换路径。

## MVP 核心结果（104 条任务，只用可观测轨迹前缀特征早期失败预警 + 全部 6 方向跨范式迁移，探索性）

运行时间：2026-12-15（第二版协议 + 104 条任务）。预注册计划与限制见 `docs/PHASE2_PLAN.md`；结果是探索性的，不宣称原创或正结果。旧 72 条结果归档在 `reports/phase2_results_72.json` / `reports/grade_sensitivity_72.json`，旧 48 条归档在 `reports/phase2_results_48.json`。

- 数据：`runs/` 中 104 条任务 × 3 范式 = 312 个 payload（每个 `(task_id, paradigm)` 取最新）；共 2343 行前缀样本；旧 72 条 216 payload/1620 行结果已归档到 `reports/phase2_results_72.json`。
- 特征：主模型只用 9 维纯前缀特征（`PRIMARY_FEATURE_NAMES`），排除结果邻近的 `has_answer`、`plan_parse_failed`、`format_hint_count`（三者仅在诊断与 rule 基线中）；不使用 `success`/`failure_label`、隐藏状态、最终答案或未来事件。
- 检查点：在线 `k1,k2,k3,k4,k6` 只读第 k 步之前 trace（未到 k 步的 run 跳过，不补造）；离线 `first/p25/p50/p75/last` 仅回顾附录。
- 评估：同范式按 `task_id` 5 折 GroupKFold；跨范式 6 个方向按 `task_id` 留出目标任务组；模型 majority / rule / logistic / PyTorch MLP。
- 完整 JSON：`reports/phase2_results.json`（`meta.protocol` 已记录 104 条版本、312 payload、2343 行）。

按桶失败数（104 条）：
- CoT：no_tool 4/39 失败，one_lookup 35/35，code_fix 30/30。
- ReAct：no_tool 2/39，one_lookup 10/35，code_fix 0/30。
- Plan-and-Execute：no_tool 11/39，one_lookup 11/35，code_fix 0/30。

同范式内在线检查点（每格 AUROC / AUPRC / recall@10%FPR；n 为到达该步的 run 数，pos 为失败数）：

| 范式 | 检查点 | n / pos | rule | logistic | MLP |
|---|---|---|---:|---|---|
| CoT | k1 | 104 / 69 | 0.659 / 0.771 / 0.319 | 0.660 / 0.751 / 0.116 | 0.755 / 0.837 / 0.275 |
| CoT | k2–k6 | 0（全部 1 步结束） | — | — | — |
| ReAct | k1 | 104 / 12 | 0.638 / 0.176 / 0.083 | 0.576 / 0.159 / 0.167 | 0.558 / 0.163 / 0.083 |
| ReAct | k2 | 65 / 10 | 0.353 / 0.143 / 0.100 | 0.559 / 0.227 / 0.200 | 0.329 / 0.132 / 0.100 |
| ReAct | k3 | 36 / 2 | 0.059 / 0.043 / 0.000 | 0.574 / 0.161 / 0.500 | 0.691 / 0.543 / 0.500 |
| ReAct | k4 | 33 / 1 | 0.031 / 0.030 / 0.000 | 0.078 / 0.030 / 0.000 | 0.078 / 0.030 / 0.000 |
| ReAct | k6 | 30 / 0 | — | — | — |
| Plan | k1 | 104 / 22 | 0.727 / 0.570 / 0.455 | 0.739 / 0.629 / 0.455 | 0.893 / 0.866 / 0.818 |
| Plan | k2 | 94 / 12 | 0.541 / 0.160 / 0.083 | 0.633 / 0.226 / 0.167 | 0.744 / 0.559 / 0.667 |
| Plan | k3 | 93 / 12 | 0.523 / 0.137 / 0.083 | 0.774 / 0.324 / 0.333 | 0.823 / 0.426 / 0.583 |
| Plan | k4 | 84 / 11 | 0.351 / 0.142 / 0.000 | 0.696 / 0.300 / 0.455 | 0.628 / 0.192 / 0.273 |
| Plan | k6 | 36 / 2 | 0.074 / 0.043 / 0.000 | 0.897 / 0.310 / 0.500 | 0.544 / 0.530 / 0.500 |

观察（104 条，正类仍偏少，后期检查点更少；不作统计结论）：
- CoT 只 1 步，k2–k6 为空；k1 MLP AUROC 0.755 / AUPRC 0.837 / recall@10%FPR 0.275，logistic 0.660 / 0.751 / 0.116，受任务桶效应影响（CoT 在 one_lookup/code_fix 全失败）。
- ReAct 12 个失败：k2 10 个、k3 2 个、k4 1 个、k6 0 个；k1/k2 的 MLP AUROC 仅 0.558/0.329，仍不能稳定早期预警。
- Plan k1 22 个失败：MLP 0.893 / 0.866 / 0.818，rule 0.727 / 0.570 / 0.455；k2–k3 MLP AUROC 0.744/0.823，k4 后正类少（11/2）指标不稳；仍是探索性，不足以证明稳定预警。
- 预测器 artifacts 已用 104 条重训（`forecast/train.py`，全部数据演示，不是泛化证据）；泛化评估只看 CV 与跨范式结果。

跨范式（k1，任务留出 GroupKFold；每格 logistic / MLP 的 AUROC / AUPRC / recall@10%FPR，括号为源正类/目标正类）：

| 源→目标 | 源/目标正类 | logistic | MLP |
|---|---:|---|---|
| CoT→ReAct | 69/12 | 0.369 / 0.096 / 0.083 | 0.523 / 0.132 / 0.167 |
| CoT→Plan | 69/22 | 0.729 / 0.614 / 0.455 | 0.703 / 0.382 / 0.455 |
| ReAct→CoT | 12/69 | 0.330 / 0.548 / 0.000 | 0.619 / 0.741 / 0.188 |
| ReAct→Plan | 12/22 | 0.404 / 0.221 / 0.045 | 0.647 / 0.615 / 0.500 |
| Plan→CoT | 22/69 | 0.409 / 0.602 / 0.043 | 0.465 / 0.606 / 0.000 |
| Plan→ReAct | 22/12 | 0.616 / 0.199 / 0.167 | 0.676 / 0.303 / 0.250 |

- k2 之后 CoT 无 rows（只有 1 步），跨范式仅剩 ReAct↔Plan；完整结果在 JSON（目标正类 0–10，大量状态 insufficient/no_rows）。
- **结论（104 条版，任务留出协议）**：同范式 CoT k1 有弱到中等信号（受桶效应影响）、Plan k1 相对较强但仅探索性（22/104 失败，MLP 0.893）、ReAct 仍弱；跨范式任务留出后信号仍混合不稳定（无一致高 AUROC/一致方向）。扩到 104 条后 ReAct 仅 +2、Plan 仅 +3 失败，继续加简单题的边际收益低；已按用户 m01716 指令停止堆题，改用受控独立重复采样协议（见下节）；最终结论以重复采样结果为准。
- 严格判分 vs 数值归一化（104 条，74 条 exact 任务，`reports/grade_sensitivity.json`）：CoT 35→35 翻 0；ReAct 62→70 翻 8（h2-003,h2-008,x2-001,x2-003,x2-005,x2-008,y2-001,y2-011）；Plan 52→60 翻 8（同）；共 16 条尾随零格式翻转；旧 72 条归档 `reports/grade_sensitivity_72.json`，旧 48 条归档 `grade_sensitivity_48.json`。
- 限制：104 条×1 次、单模型；CoT 69 个失败含大量桶效应（无工具桶 CoT 失败 4/39，但有工具桶必败），ReAct 仅 12、Plan 22 个失败；在线后期样本更少；temperature=0 重复运行是确定性、不算独立样本；majority 分组常数产生非 0.5 AUROC。

复现 104 条版：
```powershell
python -m eval.run --tasks tasks/all_tasks_v3.jsonl --paradigms cot,react,plan
python -m forecast.run_mvp --runs-dir runs --dataset-out runs/phase2_features_v3.jsonl --out reports/phase2_results.json
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl tasks/extra_tasks.jsonl tasks/extra2_tasks.jsonl --out reports/grade_sensitivity.json
python -m forecast.train --runs-dir runs --out-dir reports
python -m pytest -q
```

## MVP 核心补充结果：受控独立重复采样（temperature=0.7，repeats=2）

预注册协议见 `docs/REPEAT_PROTOCOL.md`；只取 `config.temperature≈0.7` 的 payload，每个 `(task_id, paradigm, repeat)` 取最新，与 temperature=0 主线严格分离、不合并样本量。

- 采样：104 条 × 3 范式 × 2 repeats = 624 runs（原始 payload 在本地 `runs/`，不入库）。采样结果：CoT 73/208 成功（失败 135：wrong_answer=100, format_error=35）；ReAct 186/208 成功（失败 22：wrong_answer=22）；Plan 166/208 成功（失败 42：plan_parse_error=21, wrong_answer=21）。
- 数据集：624 payload → 4672 行前缀样本；9 维纯前缀特征；在线检查点 k1/k2/k3/k4/k6；同范式按 task_id 分组 5 折 CV；跨范式 6 方向全部按 task_id 留出目标任务组。结果文件 `reports/phase2_results_repeat_t07.json`（不覆盖主线 `reports/phase2_results.json`）。

同范式内在线检查点（每格 AUROC / AUPRC / recall@10%FPR；n/pos）：

| 范式 | 检查点 | n / pos | rule | logistic | MLP |
|---|---|---|---|---|---|
| CoT | k1 | 208 / 135 | 0.630 / 0.740 / 0.259 | 0.682 / 0.732 / 0.037 | 0.727 / 0.760 / 0.178 |
| CoT | k2–k6 | 0 | — | — | — |
| ReAct | k1 | 208 / 22 | 0.640 / 0.145 / 0.045 | 0.610 / 0.168 / 0.273 | 0.609 / 0.157 / 0.091 |
| ReAct | k2 | 130 / 19 | 0.318 / 0.127 / 0.053 | 0.564 / 0.195 / 0.211 | 0.525 / 0.180 / 0.158 |
| ReAct | k3 | 72 / 4 | 0.046 / 0.046 / 0.000 | 0.812 / 0.158 / 0.000 | 0.537 / 0.094 / 0.250 |
| ReAct | k4 | 65 / 1 | 0.031 / 0.015 / 0.000 | 0.078 / 0.015 / 0.000 | 0.078 / 0.015 / 0.000 |
| ReAct | k6 | 60 / 0 | — | — | — |
| Plan | k1 | 208 / 42 | 0.750 / 0.601 / 0.500 | 0.678 / 0.629 / 0.524 | 0.832 / 0.721 / 0.571 |
| Plan | k2 | 187 / 21 | 0.506 / 0.116 / 0.000 | 0.694 / 0.185 / 0.095 | 0.787 / 0.488 / 0.571 |
| Plan | k3 | 181 / 21 | 0.515 / 0.127 / 0.000 | 0.734 / 0.291 / 0.286 | 0.783 / 0.446 / 0.667 |
| Plan | k4 | 156 / 20 | 0.399 / 0.124 / 0.000 | 0.611 / 0.197 / 0.150 | 0.511 / 0.167 / 0.250 |
| Plan | k6 | 77 / 11 | 0.192 / 0.111 / 0.000 | 0.652 / 0.286 / 0.091 | 0.513 / 0.303 / 0.273 |

跨范式（k1，任务留出 GroupKFold；每格 majority / logistic / MLP 的 AUROC / AUPRC / recall@10%FPR；括号为源/目标正类）：

| 源→目标 | 源/目标正类 | majority | logistic | MLP |
|---|---:|---|---|---|
| CoT→ReAct | 135/22 | 0.450 / 0.102 / 0.000 | 0.367 / 0.093 / 0.091 | 0.469 / 0.097 / 0.000 |
| CoT→Plan | 135/42 | 0.525 / 0.209 / 0.000 | 0.703 / 0.621 / 0.500 | 0.605 / 0.267 / 0.000 |
| ReAct→CoT | 22/135 | 0.413 / 0.615 / 0.000 | 0.302 / 0.518 / 0.000 | 0.568 / 0.678 / 0.089 |
| ReAct→Plan | 22/42 | 0.483 / 0.202 / 0.000 | 0.327 / 0.159 / 0.048 | 0.467 / 0.243 / 0.071 |
| Plan→CoT | 42/135 | 0.543 / 0.681 / 0.000 | 0.354 / 0.563 / 0.000 | 0.470 / 0.594 / 0.007 |
| Plan→ReAct | 42/22 | 0.482 / 0.103 / 0.000 | 0.470 / 0.154 / 0.136 | 0.506 / 0.141 / 0.182 |

- k2 之后 CoT 无 rows（只有 1 步），跨范式仅剩 ReAct↔Plan：react→plan majority 0.461 / logistic 0.473 / MLP 0.501（目标正类 21）；plan→react 0.290 / 0.434 / 0.488（目标正类 19）；k4/k6 目标正类 0–1 或 no_rows，无法评估。
- **最终结论（受控重复采样，temperature=0.7，624 runs）**：
  - 同范式内：CoT k1 有弱到中等信号（MLP AUROC 0.727 / AUPRC 0.760）、Plan k1 有中等差异信号（MLP 0.832 / 0.721，recall@10%FPR 0.571）且 k2/k3 AUROC 0.787/0.783 但 AUPRC 低，ReAct 仍弱（k1 MLP 0.609、k2 0.525，k3 后正类仅 4/1/0）；这些结果仍需谨慎（任务桶效应、单模型、半重复非完全独立）。
  - **跨范式迁移**：6 个方向 k1 除 CoT→Plan logistic 0.703 外均接近随机或低于 0.5（0.30–0.57），MLP 在 0.47–0.61 附近；方向、模型、检查点之间没有一致高 AUROC/一致方向，k2 后仅剩 ReAct↔Plan 且约 0.43–0.50。**在该任务分布、模型、提示与预算下，不支持“预测器能跨 CoT/ReAct/Plan 稳定迁移”的假设；报告为不支持/不可行证据（不是绝对不可能证明，也不宣称原创）。**
- 判分敏感性（重复采样，`reports/grade_sensitivity_repeat_t07.json`）：exact 任务每范式 148 个 run；CoT 73→73（0 翻）；ReAct 126→142（翻 16）；Plan 109→125（翻 16）；共 32 个尾随零格式翻转。主结果仍使用严格 exact 标签。
- 限制：temperature=0.7 的 repeats 不是完全独立的随机样本（共享任务/提示/模型，且 API 无固定 seed）；按 task_id 分组/留出降低泄漏但不能替代更大模型/任务多样性；只有单模型单 endpoint；未做显著性检验，结论为在该设置下不支持稳定跨范式迁移。
- 复现：
```powershell
python -m eval.run --tasks tasks/all_tasks_v3.jsonl --paradigms cot,react,plan --repeat 2 --temperature 0.7
python -m forecast.run_mvp --runs-dir runs --all-repeats --temperature 0.7 --dataset-out runs/phase2_features_repeat_t07.jsonl --out reports/phase2_results_repeat_t07.json
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl tasks/extra_tasks.jsonl tasks/extra2_tasks.jsonl --all-repeats --temperature 0.7 --out reports/grade_sensitivity_repeat_t07.json
```

## 核心创新（M4）：可观测前缀预警的跨范式迁移审计

协议见 `docs/CORE_INNOVATION_PROTOCOL.md`，完整报告见 `reports/CORE_INNOVATION_REPORT.md`，数字见 `reports/core_innovation_results.json`。

- 数据：104 条 × 3 范式 × 2 repeats（temperature=0.7）共 624 个 payload，生成 4672 行前缀样本；主标签为**数值归一化 exact**（42.5 = 42.50）+ pytest 结果，严格 exact 存为 `label_strict` 敏感性。翻转 32 条：CoT 0/208（失败 135→135），ReAct 16/208（22→6），Plan 16/208（42→26）。
- 特征：F0 为原 9 维纯前缀主特征；F1 追加 6 维事件级可观测特征（action 类型熵、最长连续相同 action 占比、最后一步 error observation、tool action 占比、observation/thought 平均字符数）。
- 同范式内（F1，k1，AUROC / AUPRC lift / recall@10%FPR）：CoT rule 0.630/0.091/0.259，logistic 0.742/0.109/0.037，MLP **0.961/0.329/0.852**（F0 MLP 对照 0.727/0.111/0.178）；Plan rule 0.904/0.707/0.808，logistic 0.938/0.739/0.808，MLP **0.967/0.771/0.846**（F0 MLP 0.966/0.768/0.846）；ReAct 仅 6 个正类（归一化后），F1 MLP 0.268/0.033/0.167。ReAct k2 正类 3、k3 之后 0；Plan k2–k6 正类 5/5/5/3，F1 MLP lift 仅 0.026/0.019/0.029/0.024。
- 跨范式 zero-shot（k1，任务留出；AUPRC lift，括号为 bootstrap 95% CI / p / Holm）：CoT→Plan F0 logistic **0.695（0.517, 0.817；p=.005；Holm=.428）**，F1 logistic **0.672（0.486, 0.805；p=.005；Holm=.428）**；ReAct→Plan F0 logistic **0.632（0.454, 0.781；p=.005；Holm=.428）**，但 F1 logistic −0.007；其余方向接近 0 或负值（CoT→ReAct 0.049/0.051，ReAct→CoT −0.082/−0.116，Plan→CoT −0.140/−0.128，Plan→ReAct 0.198/0.173 但目标正类仅 6）。86 个跨迁移细胞经 Holm 校正后最小 p=.428，无一显著。
- 目标侧 Platt 校准：F1 CoT→Plan logistic lift 0.672→0.452、recall 0.769→0.615；F0 ReAct→Plan 0.632→0.724，但 F1 仅 0.016；其余方向无一致改善，**校准没有统一救回迁移**。
- 按预注册阈值的判定：满足点估计条件（n_pos≥10、lift≥0.05、recall≥0.20、CI 下界>0）的方向为 CoT→Plan（F0/F1 logistic）与 ReAct→Plan（F0 logistic），共 2/6；均未通过 Holm 校正且 ReAct→Plan 在 F1 消失 → **整体判定：证据不足、偏向不支持稳定跨范式迁移**（不能宣称可行，也不能宣称绝对不可能）。
- 决策价值诊断（F1 k1，OOF 10%FPR 阈值，探索性）：同范式 CoT MLP recall 0.852 / precision 0.950、Plan MLP 0.846 / 0.667、ReAct logistic 0.167；跨范式 CoT→Plan logistic recall 0.769 / precision 0.909；真实失败样本平均提前步数 0–1，**早期提前量有限**。阈值在 OOF 上诊断性选择，不是部署策略。
- 复现：`python -m forecast.run_core_innovation --runs-dir runs --temperature 0.7 --dataset-out runs/core_innovation_features.jsonl --out reports/core_innovation_results.json`；当前 `python -m pytest -q` 为 35 passed。

## MVP 核心结果（历史 72 条版，2026-12-15；已被上方 104 条版替代）

运行时间：2026-12-15（第二版协议）。预注册计划与限制见 `docs/PHASE2_PLAN.md`；结果是探索性的，不宣称原创或正结果。

- 数据：`runs/` 中 72 条任务 × 3 范式 = 216 个 payload（每个 `(task_id, paradigm)` 取最新）；共 1620 行前缀样本（在线固定步检查点仅保留到达该步的 run；离线进度检查点为回顾性附录）。旧 48 条结果归档在 `reports/phase2_results_48.json`。
- 特征：**主模型只用 9 维纯前缀特征**，排除结果邻近的 `has_answer`、`plan_parse_failed`、`format_hint_count`（这 3 个仍在 `single_feature_auroc` 与 rule 基线诊断中报告）；不使用 `success`/`failure_label`、隐藏状态、最终答案内容或未来事件。
- 检查点：**在线 k=1,2,3,4,6** 只读取第 k 步之前的 trace（未到 k 步的 run 跳过，不补造）；离线 `first/p25/p50/p75/last` 按最终轨迹长度回看，只作为附录，不是在线触发器。
- 评估：
  - 同范式内：按 `task_id` 做 5 折 GroupKFold（shuffle=True, seed=0）OOF；模型为 majority、rule、logistic、PyTorch MLP（9→16→8→1，150 epochs）。
  - 跨范式：枚举全部 6 个有序源→目标方向；**按 task_id 留出目标任务组**（每一折把目标测试任务从源范式训练集中剔除），再在目标范式留出任务上预测；记录源/目标正类数、每折源样本数、状态与指标。
  - 完整数字见 `reports/phase2_results.json`（`within_paradigm[paradigm][checkpoint][model]`、`cross_paradigm[checkpoint][source][target][model]`、`by_bucket`）。

按桶失败数（72 条，说明任务桶效应；CoT 失败高度集中在无工具桶）：
- CoT：no_tool 3/27 失败，one_lookup 23/23，code_fix 22/22。
- ReAct：no_tool 2/27，one_lookup 8/23，code_fix 0/22。
- Plan-and-Execute：no_tool 10/27，one_lookup 9/23，code_fix 0/22。

同范式内在线检查点（每格 AUROC / AUPRC / recall@10%FPR；`n` 为到达该步的 run 数，`pos` 为失败数）：

| 范式 | 检查点 | n / pos | rule | logistic | MLP |
|---|---|---|---:|---|---|
| CoT | k1 | 72 / 48 | 0.667 / 0.778 / 0.333 | 0.798 / 0.849 / 0.292 | 0.756 / 0.810 / 0.208 |
| CoT | k2–k6 | 0（全部 1 步结束） | — | — | — |
| ReAct | k1 | 72 / 10 | 0.625 / 0.202 / 0.100 | 0.385 / 0.118 / 0.000 | 0.562 / 0.218 / 0.100 |
| ReAct | k2 | 45 / 8 | 0.372 / 0.163 / 0.000 | 0.471 / 0.207 / 0.000 | 0.546 / 0.251 / 0.000 |
| ReAct | k3 | 26 / 2 | 0.042 / 0.059 / 0.000 | 0.062 / 0.077 / 0.000 | 0.062 / 0.077 / 0.000 |
| ReAct | k4 | 24 / 1 | 0.022 / 0.042 / 0.000 | 0.087 / 0.042 / 0.000 | 0.087 / 0.042 / 0.000 |
| ReAct | k6 | 22 / 0 | — | — | — |
| Plan | k1 | 72 / 19 | 0.737 / 0.613 / 0.474 | 0.720 / 0.655 / 0.474 | 0.886 / 0.828 / 0.632 |
| Plan | k2 | 63 / 10 | 0.541 / 0.193 / 0.100 | 0.630 / 0.229 / 0.000 | 0.733 / 0.467 / 0.600 |
| Plan | k3 | 63 / 10 | 0.525 / 0.167 / 0.100 | 0.647 / 0.209 / 0.000 | 0.843 / 0.438 / 0.500 |
| Plan | k4 | 55 / 9 | 0.287 / 0.166 / 0.000 | 0.592 / 0.265 / 0.222 | 0.626 / 0.209 / 0.000 |
| Plan | k6 | 26 / 2 | 0.042 / 0.059 / 0.000 | 0.062 / 0.077 / 0.000 | 0.062 / 0.077 / 0.000 |

观察（72 条，正类仍偏少，尤其 ReAct/Plan 的后期检查点；不作统计结论）：
- CoT 只有 1 步，k2–k6 为空；k1 上 logistic AUROC 0.798 / AUPRC 0.849、rule 0.667 / 0.778，但其中包含“任务桶差异”成分（CoT 在 one_lookup/code_fix 全部失败），不能把 CoT 单范式结果当作纯“轨迹信号”证据。
- ReAct 只有 10 个失败，k3 之后只剩 2 个失败、k4 只有 1 个失败、k6 已无失败行；不能当作稳定早期预警。
- Plan k1 有 19 个失败，rule AUROC 0.737 / AUPRC 0.613 / recall@10%FPR 0.474，logistic 0.720 / 0.655 / 0.474，MLP 0.886 / 0.828 / 0.632；k2–k4 的 MLP AUROC 在 0.626–0.843，k6 只剩 2 个失败正类，logistic/MLP 的 0.062 没有意义。总体上正类有所增加，但仍不足以证明稳定早期预警；离线回顾 p50 Plan MLP 0.902 / 0.827 / 0.684（仅附录）。
- 预测器 artifact 已用 72 条重训（`forecast/train.py` 产出，含旧检查点与全特征；不是泛化证据）；泛化评估只以上述 CV 与跨范式结果为准。

跨范式（k1，任务留出 GroupKFold；每格 logistic / MLP 的 AUROC / AUPRC / recall@10%FPR，括号为源正类/目标正类）：

| 源→目标 | 源/目标正类 | logistic | MLP |
|---|---:|---|---|
| CoT→ReAct | 48/10 | 0.447 / 0.145 / 0.100 | 0.325 / 0.123 / 0.100 |
| CoT→Plan | 48/19 | 0.761 / 0.672 / 0.474 | 0.835 / 0.753 / 0.526 |
| ReAct→CoT | 10/48 | 0.307 / 0.546 / 0.021 | 0.722 / 0.824 / 0.229 |
| ReAct→Plan | 10/19 | 0.392 / 0.224 / 0.000 | 0.698 / 0.538 / 0.211 |
| Plan→CoT | 19/48 | 0.792 / 0.846 / 0.188 | 0.391 / 0.577 / 0.000 |
| Plan→ReAct | 19/10 | 0.405 / 0.176 / 0.200 | 0.674 / 0.255 / 0.100 |

- k2 之后 CoT 目标/源均无 rows（CoT 只有 1 步），跨范式只剩 ReAct↔Plan：k2 react→plan logistic 0.206 / MLP 0.334，plan→react logistic 0.231 / MLP 0.486；k3 plan→react logistic 0.896 但目标仅 2 个正类；k4 目标正类 ≤9；k6 目标正类 0–2，大量状态 `insufficient_target_classes`/`no_rows`。完整结果在 JSON。
- **结论（72 条版，任务留出协议）：** 同范式内 CoT k1 有弱到中等信号（受任务桶影响）、Plan k1 有相对较强但仅探索性的信号（19/72 失败，MLP 0.886），ReAct 仍弱；跨范式任务留出后信号仍混合不稳定（CoT→Plan MLP 0.835、Plan→CoT logistic 0.792，但反方向接近随机或反转），不能宣称“迁移可行”或“迁移不可行”。扩到 72 条后正类有所增加，但仍只 1 次运行、单模型，后续可继续扩题/增加重复后再检验；旧 48 条结果归档在 `reports/phase2_results_48.json`。
- 单特征消融：12 个特征的 `single_feature_auroc` 在 `reports/phase2_results.json` 的每个 within 结果中；结果邻近特征 `has_answer`、`plan_parse_failed`、`format_hint_count` 已从主模型特征集移除，但仍保留在 rule 基线和诊断字段中。
- 严格判分 vs 数值归一化判分敏感性（72 条，`reports/grade_sensitivity.json`）：50 条 exact 任务中，CoT 24 → 24；ReAct 40 → 46（翻 6 条：h2-003 42.5 vs 42.50、h2-008 178.8 vs 178.80、x2-001 100.3 vs 100.30、x2-003 32.5 vs 32.50、x2-005 85.0 vs 85.00、x2-008 19.8 vs 19.80）；Plan 31 → 37（同样 6 条）。主结果仍使用严格 exact 标签；这 12 个格式伪影已在结果中保留并单独报告；旧 48 条敏感性归档在 `reports/grade_sensitivity_48.json`。
- 限制：72 条任务 × 1 次、单模型、单次运行；CoT 48 个失败（含大量无工具必败题）、ReAct 10 个、Plan 19 个，正类仍少；在线检查点后期样本越来越少；`temperature=0` 的重复运行是确定性的，不能当独立样本；majority 的分组折常数因折间基准率不同产生非 0.5 AUROC；框架对照仍是扩展，不影响 MVP 核心结论。

复现第二版 MVP 核心（72 条扩展版）：
```powershell
python -m forecast.run_mvp --runs-dir runs --dataset-out runs/phase2_features_expanded.jsonl --out reports/phase2_results.json
# 历史同名入口：python -m forecast.run_phase2 ...
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl tasks/extra_tasks.jsonl --out reports/grade_sensitivity.json
python -m pytest -q
```

## 扩展结果（非 MVP 核心）：Phase 3 框架对照（基础 20 条，探索性）

- 环境：LangChain 1.7.0 / LangChain-core 1.9.5 / LangChain-openai 1.8.10 / LangGraph 1.3.3 / AutoGen 0.7.5（`requirements-framework.txt`）。
- 实现：`frameworks/langchain_react.py`（LangChain 1.7 `create_agent` 工具调用）、`frameworks/langchain_plan.py`（ChatOpenAI planner + create_agent executor）、`frameworks/autogen_react.py`（AutoGen `AssistantAgent` + `FunctionTool` + `OpenAIChatCompletionClient`，`max_tool_iterations=4`）。`eval/run.py` 增加对应 paradigm 名。共用相同任务题面、模型、工具函数与判分，并适配为统一 trace 格式。
- 运行命令：`python -m eval.run --tasks tasks/tasks.jsonl --paradigms langchain_react,langchain_plan,autogen_react --repeat 1`（基础 20 条，每框架 1 次；原始日志 `runs/frameworks_base.log`）。

| 框架/适配 | n | success_rate | avg_total_tokens | avg_wall_seconds | avg_steps | failure_label 分布 |
|---|---:|---:|---:|---:|---:|---|
| bare ReAct（对照） | 20 | 0.950 | 933.1 | 1.447 | 2.95 | success=19, wrong_answer=1 |
| bare Plan-and-Execute（对照） | 20 | 0.950 | 3710.2 | 3.287 | 6.70 | success=19, plan_parse_error=1 |
| LangChain ReAct（create_agent） | 20 | 1.000 | 2352.8 | 2.647 | 2.95 | success=20 |
| LangChain Plan（planner+executor） | 20 | 0.950 | 3275.1 | 4.311 | 4.00 | success=19, plan_parse_error=1 |
| AutoGen ReAct（AssistantAgent） | 20 | 1.000 | 2344.7 | 2.910 | 2.80 | success=20 |

观察与限制：
- LangChain/AutoGen 的 tool-calling system prompt、消息封装和 token 统计口径与裸实现不同；token/耗时只能作框架层面参考，不是严格受控的等提示词实验（只有任务、模型、工具、判分一致）。
- LangChain ReAct / AutoGen ReAct 跑通基础 20 条；b1-007 在这两者上通过（裸 ReAct 算错），不排除是框架模板带来的提示差异；只有 1 次运行。
- LangChain Plan 仍是 b1-005 `plan_parse_error`（与裸 Plan 同一题）；平均步数 4.00 少于裸 Plan 的 6.70，tokens 也低于裸 Plan（3275 vs 3710）。
- 框架对照仅跑基础 20 条；28 条 hard + 24 条 extra 任务未跑框架，不能和 72 条裸结果直接跨表比较。

## 边界（不是这个项目要做的事）

- 不是训模型，不是造新范式。
- **不做"运行中切换范式"**。先把这个测准；若有余力，再作为附录实验。
- 项目 MVP 核心已按 `docs/PHASE2_PLAN.md` 完成一版探索性实现：只用可观测前缀特征的早期失败预警 + CoT/ReAct/Plan 全部两两方向（6 个）的跨范式迁移评估 + 可加载预测器；不宣称原创方法或必然正结果（结果见上节与 `reports/phase2_results.json`）。三范式对照与 Phase 3 基础 20 条框架对照是数据底座/扩展，仍是非受控探索，不做运行中切换范式。

## 环境与技术栈（已确定）

- 环境：Windows + PowerShell；Python 3.13.9（全局解释器，暂无 venv）
- 数据底座（Phase 1，已实现）：Python 标准库 + `openai 3.69.1`（DeepSeek OpenAI 兼容接口）+ `pytest 9.2.0`
- MVP 核心（原 Phase 2，已实现）：`numpy 2.3.5`、`pandas 3.1.2`、`scikit-learn 1.10.0`、`torch 2.15.0`
- 扩展（Phase 3，已安装一版）：LangChain 1.7.0、LangGraph 1.3.3、AutoGen 0.7.5
- 配置：项目根目录 `.env`（不提交）：`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL=https://api.deepseek.com`、`MODEL=deepseek-chat`、`MAX_STEPS=12`
- 数据与记录：任务集 JSONL；每次 run 的 trace 写 JSON 到 `runs/`（不入库）；无数据库、无 Web UI、无 Docker
- 依赖文件：`requirements.txt`（数据底座）、`requirements-ml.txt`（MVP 核心）、`requirements-framework.txt`（扩展）

## 目录

```
agent-paradigm-eval/
  README.md                  ← 本文件（就是报告）
  AGENTS.md                  ← 给 AI 编码代理看的工程手册
  docs/paradigm-spec.md      ← 三种范式的实现规格
  docs/NEXT_WORK_PROMPT.md   ← 三范式数据底座阶段工作提示词（历史）
  docs/PHASE2_PLAN.md        ← MVP 核心预注册计划、特征与评估口径（原 Phase 2 编号）
  docs/REPEAT_PROTOCOL.md    ← 受控独立重复采样协议（temperature=0.7）与结果
  docs/PHASE3_PLAN.md        ← 扩展：Phase 3 框架对照计划与限制
  scripts/build_hard_tasks.py← 28 条 hard 任务与夹具生成脚本
  scripts/build_extra_tasks.py ← 24 条 extra 任务与夹具生成脚本
  scripts/build_extra2_tasks.py ← 32 条 extra2 任务与夹具生成脚本
  tasks/README.md            ← 任务格式与三桶说明
  tasks/tasks.jsonl          ← 基础 20 条任务（7 no_tool + 7 one_lookup + 6 code_fix）
  tasks/hard_tasks.jsonl     ← 28 条 hard 任务
  tasks/extra_tasks.jsonl    ← 24 条 extra 任务
  tasks/extra2_tasks.jsonl   ← 32 条 extra2 任务
  tasks/all_tasks.jsonl      ← 48 条合并任务（基础 + hard）
  tasks/all_tasks_expanded.jsonl ← 72 条合并任务（基础 + hard + extra）
  tasks/all_tasks_v3.jsonl   ← 104 条合并任务（基础 + hard + extra + extra2）
  frameworks/                ← LangChain / LangGraph / AutoGen 适配器
  lab/common.py              ← 共享解析器与结果结构
  lab/llm.py                 ← DeepSeek 调用封装
  lab/tools.py               ← 共享工具
  lab/cot_bare.py            ← CoT 裸实现
  lab/react_bare.py          ← ReAct 裸实现
  lab/plan_bare.py           ← Plan-and-Execute 裸实现
  forecast/features.py       ← 轨迹前缀特征提取（仅可观测）
  forecast/dataset.py        ← payload 去重与特征数据集构建
  forecast/evaluate.py       ← baseline / logistic / PyTorch MLP 与指标
  forecast/run_mvp.py        ← MVP 核心 CLI 入口（早期失败预警 + 全部跨范式迁移）
  forecast/run_phase2.py     ← 历史同名入口（同 MVP 核心逻辑）
  forecast/train.py          ← 训练并保存预测器 artifact
  forecast/predict.py        ← 加载 artifact 对单条 payload 预测
  forecast/grade_sensitivity.py ← 严格 exact vs 数值归一化判分敏感性检查
  eval/grade.py              ← 独立判分脚本
  eval/run.py                ← 运行 runner（含 Phase 3 框架名）
  reports/phase2_results.json← MVP 核心评估结果（104 条主线，入库）
  reports/phase2_results_repeat_t07.json← 受控重复采样结果（入库）
  reports/phase2_results_72.json / phase2_results_48.json ← 旧版归档
  reports/grade_sensitivity.json / grade_sensitivity_repeat_t07.json ← 判分敏感性结果
  reports/grade_sensitivity_72.json / grade_sensitivity_48.json ← 旧版敏感性归档
  reports/phase2_mlp_*.pt    ← 演示用 PyTorch 预测器 artifact（入库）
  pytest.ini                 ← pytest testpaths=tests
  tests/                     ← 单元测试
  runs/                      ← trace 与结果表（不入库）
  notes/failures.md          ← 失败记录
  requirements.txt / requirements-ml.txt / requirements-framework.txt
```

## 两周路线

- 第 1 天：建仓库、定任务格式、写 README 第一节。
- 第 2–4 天：手写三个裸实现（不 import 框架）。
- 第 5–7 天：20 条任务 + 判分脚本。
- 第 8–10 天：跑完，出第一张表。
- 第 11–14 天：失败分类 + 补实现 + 写报告。

## 复现

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ml.txt
python -m pip install -r requirements-framework.txt
# 在项目根目录创建 .env，内容参考 config.example.env（不要把 .env 提交）
python -m pytest -q
python -m eval.run --tasks tasks/tasks.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks_expanded.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks_v3.jsonl --paradigms cot,react,plan
python -m eval.run --tasks tasks/all_tasks_v3.jsonl --paradigms cot,react,plan --repeat 2 --temperature 0.7
python -m eval.run --tasks tasks/tasks.jsonl --paradigms langchain_react,langchain_plan,autogen_react --repeat 1
python -m forecast.run_mvp --runs-dir runs --dataset-out runs/phase2_features_v3.jsonl --out reports/phase2_results.json
# 或历史同名入口：
python -m forecast.run_phase2 --runs-dir runs --dataset-out runs/phase2_features_v3.jsonl --out reports/phase2_results.json
python -m forecast.run_mvp --runs-dir runs --all-repeats --temperature 0.7 --dataset-out runs/phase2_features_repeat_t07.jsonl --out reports/phase2_results_repeat_t07.json
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl tasks/extra_tasks.jsonl tasks/extra2_tasks.jsonl --out reports/grade_sensitivity.json
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl tasks/extra_tasks.jsonl tasks/extra2_tasks.jsonl --all-repeats --temperature 0.7 --out reports/grade_sensitivity_repeat_t07.json
python -m forecast.train --runs-dir runs --out-dir reports
```

> `eval.run` 已实现并跑通基础 20 条 × 3 范式、扩展 48 条 × 3 范式、扩展 72 条 × 3 范式、扩展 104 条 × 3 范式、104 条 × 3 范式 × 2 repeats（temperature=0.7）、基础 20 条 × 3 框架；`python -m pytest -q` 当前 32 个测试全部通过。`runs/` 不在仓库里，复现结果需先运行上面的评测命令生成 payload。

## 下一步

MVP 核心已完成：受控独立重复采样（temperature=0.7，624 runs）下，同范式 CoT/Plan 有弱到中等的早期失败预警信号、ReAct 仍弱；跨范式 6 个方向任务留出结果混合不稳定，不支持“预测器能跨 CoT/ReAct/Plan 稳定迁移”，作为不支持/不可行证据报告，不宣称原创。104 条之后的进一步扩展不是必需；可选：更大任务多模型/更多 repeats 重做检验，或把 Phase 3 框架对照扩到 48/104 条。无法推进时已按用户 m01716 停下检查并更换了路径（简单扩题→受控重复采样），不继续盲目堆题。
