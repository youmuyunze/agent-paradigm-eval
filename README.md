# Agent 推理范式实测（agent-paradigm-eval）

> 在**固定模型、固定任务集、固定工具**上，量化 CoT / ReAct / Plan-and-Execute 三种范式的成功率、token 成本、耗时与失败模式。

## 要回答的问题

1. 同一模型、同一批任务下，三种范式各自成功率多少？差多少？
2. 谁更省钱、谁更快？差距在不同任务类型上怎么变？
3. 三种范式分别是怎么失败的？（失败分类统计）

**假设（可证伪）：**

- H1：不存在单一范式在所有任务上占优。
- H2：Plan-and-Execute 在长程任务上更省 token，但前提错一次就整段报废。
- H3：CoT 在信息全在题面的任务上最划算，在需要工具的任务上会败。

## 依据

- Select-then-Solve（arXiv:2604.06753）在 4 个模型 × 10 个基准上跑了约 18,000 次：没有单一范式占优，oracle 选择比最佳固定范式平均高 17.1pp。
- 但它只在英文通用基准上测过，没告诉我们：中文任务、代码修复这类具体领域、我们这种预算下该怎么选。本项目就补这个。

## 方法（固定变量）

- 模型：deepseek-chat，temperature=0，同一个 endpoint。
- 任务集：基础 20 条 + 硬题扩展 28 条 = 48 条，三桶（见 `tasks/README.md`）。
- 工具：`read_file` / `list_dir` / `write_file` / `run_test`，三种范式共用同一套。
- 上限：每任务 `max_steps=12`、token 预算一致。
- 判分：脚本自动判分，不用模型自评。
- 记录：每次 run 的完整 trace 存 JSON。

## 指标

| 指标 | 说明 |
|---|---|
| success_rate | 成功数 / 该范式任务总数 |
| avg_total_tokens | 平均总 token |
| avg_cost | 按定价估算的花费 |
| avg_wall_seconds | 平均墙钟耗时 |
| avg_steps | 平均步数 |
| failure_label 分布 | 失败类型的计数（见 docs/paradigm-spec.md） |

## 当前结果（M2：20 条任务 × 3 范式 × 1 次）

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

## 扩展结果（48 条任务：基础 20 + hard 28，2026-12-15）

为给 Phase 2 增加失败样本，新增 28 条更难的题（`tasks/hard_tasks.jsonl`，由 `scripts/build_hard_tasks.py` 生成；合并为 `tasks/all_tasks.jsonl` 48 条）。三范式共用同一 runner，仍为 1 次/组合，原始 trace 在本地 `runs/`。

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

## Phase 2 结果（M3：可观测轨迹特征的早期失败预警，探索性）

运行时间：2026-12-15。**预注册计划与限制见 `docs/PHASE2_PLAN.md`**；结果是探索性的，不宣称原创或正结果。

- 数据：`runs/` 中 48 条任务 × 3 范式 = 144 个 payload（每个 `(task_id, paradigm)` 取最新）；按 `first / p25 / p50 / p75 / last` 五个进度检查点生成 720 行前缀样本。
- 特征：12 维可观测前缀特征（token、增长比、工具 action、重复率、错误 observation、格式提示、STEP_DONE、has_answer、plan 解析状态等）；不使用 `success`/`failure_label`、隐藏状态、最终答案内容或未来事件（检查点本身按完整轨迹步数回看，是离线分析口径）。
- 评估：同范式内按 `task_id` 做 5 折 GroupKFold（shuffle=True, seed=0）OOF；模型为 majority、rule、logistic、PyTorch MLP（12→16→8→1，150 epochs）。跨范式以 CoT 为源直接预测 ReAct / Plan。完整数字见 `reports/phase2_results.json`。失败正类：CoT 31/48、ReAct 5/48、Plan 10/48（标签 1=失败）。

同范式内（每格 AUROC / AUPRC / recall@10%FPR；CoT 只有 1 步，五个检查点相同）：

| 范式 | 检查点 | 失败/总数 | majority AUROC | rule | logistic | MLP |
|---|---|---:|---:|---|---|---|
| CoT | first..last | 31/48 | 0.433 | 0.661 / 0.760 / 0.323 | 0.835 / 0.893 / 0.290 | 0.864 / 0.912 / 0.419 |
| ReAct | first | 5/48 | 0.307 | 0.658 / 0.204 / 0.200 | 0.491 / 0.114 / 0.000 | 0.616 / 0.171 / 0.000 |
| ReAct | p25 | 5/48 | 0.307 | 0.637 / 0.204 / 0.200 | 0.672 / 0.165 / 0.000 | 0.728 / 0.242 / 0.400 |
| ReAct | p50 | 5/48 | 0.307 | 0.560 / 0.204 / 0.200 | 0.370 / 0.094 / 0.000 | 0.477 / 0.358 / 0.400 |
| ReAct | p75 | 5/48 | 0.307 | 0.519 / 0.153 / 0.200 | 0.221 / 0.077 / 0.000 | 0.465 / 0.112 / 0.000 |
| ReAct | last | 5/48 | 0.307 | 0.453 / 0.150 / 0.200 | 0.263 / 0.081 / 0.000 | 0.430 / 0.107 / 0.000 |
| Plan | first | 10/48 | 0.325 | 0.750 / 0.604 / 0.500 | 0.576 / 0.599 / 0.500 | 0.692 / 0.637 / 0.500 |
| Plan | p25 | 10/48 | 0.325 | 0.724 / 0.604 / 0.500 | 0.700 / 0.631 / 0.500 | 0.755 / 0.655 / 0.500 |
| Plan | p50 | 10/48 | 0.325 | 0.721 / 0.683 / 0.600 | 0.666 / 0.671 / 0.600 | 0.858 / 0.754 / 0.600 |
| Plan | p75 | 10/48 | 0.325 | 0.717 / 0.685 / 0.600 | 0.661 / 0.661 / 0.600 | 0.772 / 0.721 / 0.700 |
| Plan | last | 10/48 | 0.325 | 0.718 / 0.669 / 0.600 | 0.779 / 0.715 / 0.600 | 0.834 / 0.736 / 0.600 |

观察（48 条任务 × 1 次，正类仍少，均不作统计结论）：
- CoT 失败样本最多（31/48），且有弱到中等信号：MLP AUROC 0.864 / AUPRC 0.912 / recall@10%FPR 0.419；logistic 0.835 / 0.893 / 0.290；rule 0.661 / 0.760 / 0.323。
- ReAct 仅 5 个失败：MLP 在 p25 达 AUROC 0.728 / AUPRC 0.242 / recall@10%FPR 0.400，但其它检查点接近随机或反向（first 0.616、p50 0.477、p75 0.465、last 0.430）；rule 0.453–0.658。不能稳定预警。
- Plan 有 10 个失败：MLP 在 p50 达 AUROC 0.858 / AUPRC 0.754 / recall@10%FPR 0.600；logistic 在 last 为 0.779 / 0.715 / 0.600；但仍只有 10 个正类、单数据集、单次运行，不能当泛化结果。
- 跨范式（CoT → ReAct / Plan）：ReAct 目标 5 个正类，MLP first AUROC 0.798 / AUPRC 0.327 / recall 0.400，但后续检查点在约 0.43–0.73 间波动；Plan 目标 10 个正类，logistic first..last AUROC 0.721 / 0.736 / 0.751 / 0.788 / 0.796（AUPRC 0.640 / 0.644 / 0.647 / 0.700 / 0.676，recall 0.5），MLP 在 Plan 目标恒为 0.250 / 0.162 / 0。结果混合且不稳定，**不能宣称迁移可行或不可行**。
- 限制：48 条任务 × 1 次、单模型；ReAct 5 个失败、Plan 10 个失败，正类过少；检查点按完整轨迹长度回看，不是在线部署触发器；严格 exact 判分把 h2-003 / h2-008 的尾随零格式差异计入 `wrong_answer`；majority 的分组折常数因折间基准率不同产生非 0.5 AUROC。
- 预测器演示：`forecast/train.py` 按 `cot:last, react:p25, plan:p50` 训练并保存 3 个 PyTorch MLP artifact（`reports/phase2_mlp_*.pt`，全部数据演示，不是泛化证据）；`forecast/predict.py` 可加载 artifact 对单条 run payload 输出 risk（例：p50 Plan 模型对 b1-005 输出约 0.9995）。泛化评估只看上面的 GroupKFold 结果。

复现 Phase 2：
```powershell
python -m forecast.run_phase2 --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json
python -m forecast.train --runs-dir runs --out-dir reports
python -m forecast.predict --model reports\phase2_mlp_plan_p50.pt --payload runs\20261215-131549-324129_b1-005_plan_r1.json
```

## 扩展结果：Phase 3 框架对照（基础 20 条，探索性）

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
- Phase 2 已按 `docs/PHASE2_PLAN.md` 做过一版探索性检验：同范式内可观测轨迹特征早期失败预警 + 跨范式迁移探索；不宣称原创方法或必然正结果（结果见上节与 `reports/phase2_results.json`）。Phase 3 已做一版基础 20 条框架对照（见上节），仍是非受控探索，不做运行中切换范式。

## 环境与技术栈（已确定）

- 环境：Windows + PowerShell；Python 3.13.9（全局解释器，暂无 venv）
- Phase 1（已实现）：Python 标准库 + `openai 3.69.1`（DeepSeek OpenAI 兼容接口）+ `pytest 9.2.0`
- Phase 2：`numpy 2.3.5`、`pandas 3.1.2`、`scikit-learn 1.10.0`、`torch 2.15.0`
- Phase 3（已安装一版）：LangChain 1.7.0、LangGraph 1.3.3、AutoGen 0.7.5
- 配置：项目根目录 `.env`（不提交）：`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL=https://api.deepseek.com`、`MODEL=deepseek-chat`、`MAX_STEPS=12`
- 数据与记录：任务集 JSONL；每次 run 的 trace 写 JSON 到 `runs/`（不入库）；无数据库、无 Web UI、无 Docker
- 依赖文件：`requirements.txt`（Phase 1）、`requirements-ml.txt`（Phase 2）、`requirements-framework.txt`（Phase 3）

## 目录

```
agent-paradigm-eval/
  README.md                  ← 本文件（就是报告）
  AGENTS.md                  ← 给 AI 编码代理看的工程手册
  docs/paradigm-spec.md      ← 三种范式的实现规格
  docs/NEXT_WORK_PROMPT.md   ← MVP 阶段工作提示词（历史）
  docs/PHASE2_PLAN.md        ← Phase 2 预注册计划、特征与评估口径
  docs/PHASE3_PLAN.md        ← Phase 3 框架对照计划与限制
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
  forecast/run_phase2.py     ← Phase 2 CLI 入口
  forecast/train.py          ← 训练并保存预测器 artifact
  forecast/predict.py        ← 加载 artifact 对单条 payload 预测
  eval/grade.py              ← 独立判分脚本
  eval/run.py                ← 运行 runner（含 Phase 3 框架名）
  reports/phase2_results.json← Phase 2 探索性评估结果（入库）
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
python -m forecast.run_phase2 --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json
python -m forecast.train --runs-dir runs --out-dir reports
```

> `eval.run` 已实现并跑通基础 20 条 × 3 范式、扩展 48 条 × 3 范式、基础 20 条 × 3 框架；`python -m pytest -q` 当前 22 个测试全部通过。`runs/` 不在仓库里，复现结果需先运行上面的评测命令生成 payload。

## 下一步

Phase 1（MVP + M2 20 条基线）、Phase 2 探索性一版、Phase 3 框架对照一版已完成。剩余可选项：扩大 Phase 2 任务/失败样本与重复次数（当前 ReAct 5 个失败、Plan 10 个失败，跨范式迁移不可判定），以及把 Phase 3 框架对照扩到 hard/48 条任务；当前版本不宣称原创方法或正结果。
