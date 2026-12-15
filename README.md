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

- 模型：deepseek-chat，temperature=0，同一个 endpoint。
- 任务集：基础 20 条 + 硬题扩展 28 条 = 48 条，三桶（见 `tasks/README.md`）。
- 工具：`read_file` / `list_dir` / `write_file` / `run_test`，三种范式共用同一套。
- 上限：每任务 `max_steps=12`、token 预算一致。
- 判分：脚本自动判分，不用模型自评。
- 记录：每次 run 的完整 trace 存 JSON。

## MVP 核心功能（最简必需范围）

1. **特征**：`forecast/features.py` 从 trace 前缀抽 12 维纯可观测特征（token、增长比、工具 action、重复率、错误 observation、格式提示、STEP_DONE、has_answer、plan 解析状态等），不读 `success`/`failure_label`/最终答案/隐藏状态。
2. **同范式内早期失败预警**：在 `first / p25 / p50 / p75 / last` 五个检查点，用按 `task_id` 分组的 5 折 GroupKFold 评估 majority / rule / logistic / PyTorch MLP，输出 AUROC、AUPRC、recall@10%FPR。
3. **跨范式迁移**：以 CoT / ReAct / Plan-and-Execute 的每个范式为源，直接预测另外两个目标（共 6 个有序源→目标方向），记录源/目标正类数与指标。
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

## MVP 核心结果（只用可观测轨迹前缀特征做早期失败预警 + 预测器跨 CoT/ReAct/Plan 迁移，探索性）

运行时间：2026-12-15（第二版协议）。预注册计划与限制见 `docs/PHASE2_PLAN.md`；结果是探索性的，不宣称原创或正结果。

- 数据：`runs/` 中 48 条任务 × 3 范式 = 144 个 payload（每个 `(task_id, paradigm)` 取最新）；共 1077 行前缀样本（在线固定步检查点仅保留到达该步的 run；离线进度检查点为回顾性附录）。
- 特征：**主模型只用 9 维纯前缀特征**，排除结果邻近的 `has_answer`、`plan_parse_failed`、`format_hint_count`（这 3 个仍在 `single_feature_auroc` 与 rule 基线诊断中报告）；不使用 `success`/`failure_label`、隐藏状态、最终答案内容或未来事件。
- 检查点：**在线 k=1,2,3,4,6** 只读取第 k 步之前的 trace（未到 k 步的 run 跳过，不补造）；离线 `first/p25/p50/p75/last` 按最终轨迹长度回看，只作为附录，不是在线触发器。
- 评估：
  - 同范式内：按 `task_id` 做 5 折 GroupKFold（shuffle=True, seed=0）OOF；模型为 majority、rule、logistic、PyTorch MLP（9→16→8→1，150 epochs）。
  - 跨范式：枚举全部 6 个有序源→目标方向；**按 task_id 留出目标任务组**（每一折把目标测试任务从源范式训练集中剔除），再在目标范式留出任务上预测；记录源/目标正类数、每折源样本数、状态与指标。
  - 完整数字见 `reports/phase2_results.json`（`within_paradigm[paradigm][checkpoint][model]`、`cross_paradigm[checkpoint][source][target][model]`、`by_bucket`）。

按桶失败数（说明任务桶效应；CoT 失败高度集中在无工具桶）：
- CoT：no_tool 2/19 失败，one_lookup 15/15，code_fix 14/14。
- ReAct：no_tool 1/19，one_lookup 4/15，code_fix 0/14。
- Plan-and-Execute：no_tool 6/19，one_lookup 4/15，code_fix 0/14。

同范式内在线检查点（每格 AUROC / AUPRC / recall@10%FPR；`n` 为到达该步的 run 数，`pos` 为失败数）：

| 范式 | 检查点 | n / pos | rule | logistic | MLP |
|---|---|---:|---|---|---|
| CoT | k1 | 48 / 31 | 0.661 / 0.760 / 0.323 | 0.822 / 0.866 / 0.290 | 0.722 / 0.739 / 0.032 |
| CoT | k2–k6 | 0（全部 1 步结束） | — | — | — |
| ReAct | k1 | 48 / 5 | 0.658 / 0.204 / 0.200 | 0.467 / 0.109 / 0.000 | 0.570 / 0.160 / 0.000 |
| ReAct | k2 | 29 / 4 | 0.590 / 0.168 / 0.000 | 0.330 / 0.126 / 0.000 | 0.405 / 0.188 / 0.250 |
| ReAct | k3 | 16 / 2 | 0.000 / 0.096 / 0.000 | 0.607 / 0.577 / 0.500 | 0.964 / 0.833 / 1.000 |
| ReAct | k4 | 15 / 1 | 0.000 / 0.067 / 0.000 | 0.071 / 0.067 / 0.000 | 0.071 / 0.067 / 0.000 |
| ReAct | k6 | 14 / 0 | — | — | — |
| Plan | k1 | 48 / 10 | 0.750 / 0.604 / 0.500 | 0.589 / 0.602 / 0.500 | 0.703 / 0.642 / 0.500 |
| Plan | k2 | 43 / 5 | 0.587 / 0.193 / 0.200 | 0.200 / 0.086 / 0.000 | 0.642 / 0.425 / 0.400 |
| Plan | k3 | 43 / 5 | 0.511 / 0.128 / 0.000 | 0.479 / 0.150 / 0.200 | 0.716 / 0.328 / 0.400 |
| Plan | k4 | 37 / 4 | 0.364 / 0.129 / 0.000 | 0.197 / 0.082 / 0.000 | 0.735 / 0.283 / 0.500 |
| Plan | k6 | 16 / 2 | 0.000 / 0.096 / 0.000 | 1.000 / 1.000 / 1.000 | 1.000 / 1.000 / 1.000 |

观察（正类仍少，尤其 ReAct/Plan 的后期检查点；不作统计结论）：
- CoT 只有 1 步，k2–k6 为空；k1 上 logistic AUROC 0.822 / AUPRC 0.866，但其中包含“任务桶差异”成分（CoT 在 one_lookup/code_fix 几乎必败），不能把 CoT 单范式结果当作纯“轨迹信号”证据。
- ReAct 只有 5 个失败，k3 的 2 个失败使 MLP 指标看似高（0.964），k4 只有 1 个失败、k6 已无失败行；不能当作稳定早期预警。
- Plan k1 有 10 个失败，rule AUROC 0.750 / AUPRC 0.604 / recall@10%FPR 0.500，MLP 0.703 / 0.642 / 0.500；k6 只剩 2 个失败正类，logistic/MLP 的 1.000 没有统计意义。总体上还没有足够正类证明稳定早期预警。
- 预测器 artifact 仍是演示（`forecast/train.py` 产出，含旧检查点与全特征；不是泛化证据）；泛化评估只以上述 CV 与跨范式结果为准。

跨范式（k1，任务留出 GroupKFold；每格 logistic / MLP 的 AUROC / AUPRC / recall@10%FPR，括号为源正类/目标正类）：

| 源→目标 | 源/目标正类 | logistic | MLP |
|---|---:|---|---|
| CoT→ReAct | 31/5 | 0.347 / 0.096 / 0.000 | 0.440 / 0.133 / 0.200 |
| CoT→Plan | 31/10 | 0.729 / 0.640 / 0.500 | 0.763 / 0.578 / 0.400 |
| ReAct→CoT | 5/31 | 0.220 / 0.501 / 0.000 | 0.727 / 0.834 / 0.355 |
| ReAct→Plan | 5/10 | 0.332 / 0.171 / 0.000 | 0.470 / 0.224 / 0.000 |
| Plan→CoT | 10/31 | 0.615 / 0.755 / 0.129 | 0.380 / 0.553 / 0.000 |
| Plan→ReAct | 10/5 | 0.607 / 0.229 / 0.200 | 0.835 / 0.332 / 0.400 |

- k2 之后 CoT 目标/源均无 rows（CoT 只有 1 步），跨范式只剩 ReAct↔Plan：k2 logistic 双向 AUROC 0.38–0.44；k3 Plan→ReAct logistic 0.786 但目标仅 2 个正类；k4 目标正类 ≤4；k6 目标正类 0–2，大量状态 `insufficient_target_classes`/`no_rows`。完整结果在 JSON。
- **结论（第二版，任务留出协议）：** 同范式内只有 CoT 的弱到中等信号与 Plan k1 的弱信号，且 CoT 受任务桶效应影响；跨范式任务留出后信号大多接近随机或随检查点大幅波动，不能宣称“迁移可行”或“迁移不可行”。当前 48 条任务 × 1 次、ReAct 5 个失败 / Plan 10 个失败是根本限制，需要在后续扩题重跑中增加正类样本，而不能靠改判分器或造必败题凑数。
- 单特征消融：12 个特征的 `single_feature_auroc` 在 `reports/phase2_results.json` 的每个 within 结果中；结果邻近特征 `has_answer`、`plan_parse_failed`、`format_hint_count` 已从主模型特征集移除，但仍保留在 rule 基线和诊断字段中。
- 严格判分 vs 数值归一化判分敏感性：`forecast/grade_sensitivity.py` 输出 `reports/grade_sensitivity.json`：34 条 exact 任务中，CoT 严格 17 成功、数值归一化仍 17；ReAct 29 → 31（翻 2 条：h2-003 42.5 vs 42.50、h2-008 178.8 vs 178.80）；Plan 24 → 26（同样两条）。主结果仍使用严格 exact 标签；这 4 个格式伪影已在结果中保留并单独报告。
- 限制：48 条任务 × 1 次、单模型、单次运行；ReAct 5 个失败、Plan 10 个失败，正类过少；检查点是离线回看 + 在线固定步的混合报告，在线检查点后期样本越来越少；`temperature=0` 的重复运行是确定性的，不能当独立样本；当前未扩题到更多任务，也未做更复杂模型/更多随机种子；majority 的分组折常数因折间基准率不同产生非 0.5 AUROC；框架对照仍是扩展，不影响 MVP 核心结论。

复现第二版 MVP 核心：
```powershell
python -m forecast.run_mvp --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json
# 历史同名入口：python -m forecast.run_phase2 ...
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl --out reports/grade_sensitivity.json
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
- 框架对照仅跑基础 20 条；28 条 hard 任务未跑框架，不能和 48 条裸结果直接跨表比较。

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
  docs/PHASE3_PLAN.md        ← 扩展：Phase 3 框架对照计划与限制
  scripts/build_hard_tasks.py← 28 条 hard 任务与夹具生成脚本
  tasks/README.md            ← 任务格式与三桶说明
  tasks/tasks.jsonl          ← 基础 20 条任务（7 no_tool + 7 one_lookup + 6 code_fix）
  tasks/hard_tasks.jsonl     ← 28 条 hard 任务
  tasks/all_tasks.jsonl      ← 48 条合并任务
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
  reports/phase2_results.json← MVP 核心评估结果（入库）
  reports/grade_sensitivity.json← 判分敏感性结果（入库）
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
python -m eval.run --tasks tasks/tasks.jsonl --paradigms langchain_react,langchain_plan,autogen_react --repeat 1
python -m forecast.run_mvp --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json
# 或历史同名入口：
python -m forecast.run_phase2 --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json
python -m forecast.grade_sensitivity --runs-dir runs --tasks tasks/tasks.jsonl tasks/hard_tasks.jsonl --out reports/grade_sensitivity.json
python -m forecast.train --runs-dir runs --out-dir reports
```

> `eval.run` 已实现并跑通基础 20 条 × 3 范式、扩展 48 条 × 3 范式、基础 20 条 × 3 框架；`python -m pytest -q` 当前 30 个测试全部通过。`runs/` 不在仓库里，复现结果需先运行上面的评测命令生成 payload。

## 下一步

MVP 核心第二版协议已跑通：在线固定步检查点（k1/k2/k3/k4/k6）+ 离线回看附录；主模型 9 维纯前缀特征（排除 `has_answer`/`plan_parse_failed`/`format_hint_count`）；同范式内按 task_id 分组 CV；跨范式 6 方向全部按 task_id 留出目标任务组；另做分桶失败统计与严格 exact vs 数值归一化判分敏感性检查。当前 48 条任务 × 1 次下仍只有 CoT 的弱到中等信号与 Plan k1 的弱信号，ReAct 5 个失败 / Plan 10 个失败，跨范式迁移信号不稳定，不能判定可行/不可行。下一步应扩题/增加重复以增加正类样本（优先 one_lookup/no_tool 的 ReAct/Plan 难例），或可选把框架对照扩到 48 条；当前版本不宣称原创方法或正结果。
