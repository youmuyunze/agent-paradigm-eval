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
- 任务集：20 条，三桶（见 `tasks/README.md`）。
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

## Phase 2 结果（M3：可观测轨迹特征的早期失败预警，探索性）

运行时间：2026-12-15。**预注册计划与限制见 `docs/PHASE2_PLAN.md`**；结果是探索性的，不宣称原创或正结果。

- 数据：Phase 1 的 60 个 run（20 条任务 × 3 范式，取每个 `(task_id, paradigm)` 最新 payload）；按 `first / p25 / p50 / p75 / last` 进度检查点生成 300 行前缀样本。
- 特征：12 维可观测前缀特征（token、增长比、工具 action、重复率、错误 observation、格式提示、STEP_DONE、has_answer、plan 解析状态等）；不使用 `success`/`failure_label`、隐藏状态、最终答案内容或未来事件。
- 评估：同范式内按 `task_id` 做 5 折 GroupKFold（shuffle=True, seed=0），OOF 预测；模型为 majority、rule、logistic、PyTorch MLP（12→16→8→1，150 epochs）。跨范式以 CoT 为源，直接预测 ReAct / Plan。完整数字见 `reports/phase2_results.json`。

同范式内（AUROC / AUPRC；`first` 与 `last`，中间检查点见 JSON；CoT 只有 1 步所以各检查点相同）：

| 范式 | 检查点 | 失败/总数 | majority AUROC | rule AUROC / AUPRC | logistic AUROC / AUPRC | MLP AUROC / AUPRC |
|---|---|---:|---:|---:|---:|---:|
| CoT | first / last | 13/20 | 0.192 | 0.692 / 0.785 | 0.626 / 0.752 | 0.681 / 0.825 |
| ReAct | first | 1/20 | 0.079 | 0.158 / 0.050 | 0.079 / 0.050 | 0.079 / 0.050 |
| ReAct | last | 1/20 | 0.079 | 0.316 / 0.050 | 0.079 / 0.050 | 0.079 / 0.050 |
| Plan-and-Execute | first | 1/20 | 0.079 | 1.000 / 1.000 | 0.079 / 0.050 | 0.079 / 0.050 |
| Plan-and-Execute | last | 1/20 | 0.079 | 1.000 / 1.000 | 0.079 / 0.050 | 0.079 / 0.050 |

观察（样本极小，均不作统计结论）：
- 只有 CoT 有足够失败样本（13/20），且只有弱到中等信号：rule AUROC 0.692 / AUPRC 0.785 / recall@10%FPR 0.385；MLP AUROC 0.681 / AUPRC 0.825 / recall@10%FPR 0.308；logistic AUROC 0.626 / AUPRC 0.752 / recall@10%FPR 0.077。单特征 AUROC 最高的是 `has_answer` 0.308、`tokens_latest`/`tokens_cum` 0.198（方向为“有答案/更多 token 更可能成功”，标签 1=失败）；其余特征为 0.5。
- ReAct 20 条中只有 1 个失败（b1-007，一步内算错 9.6 vs 8），没有错误/格式事件，单靠这些可观测前缀特征无法稳定预警；logistic/MLP AUROC 0.079，rule 从 0.158（first）到 0.316（last）。这是当前数据的真实限制，不是模型“差一点就成功”。
- Plan-and-Execute 20 条中也只有 1 个失败（b1-005，`plan_parse_error`）；rule 靠 `plan_parse_failed`/`error_obs_rate` 恰好把唯一失败排在最前，AUROC 1.000 只有 1 个正类，不能当作泛化证据；logistic/MLP 0.079。
- 跨范式（CoT → ReAct / Plan）：ReAct 目标仅 1 个正类（logistic/MLP AUROC 约 0.05–0.79 间波动），Plan 目标也仅 1 个正类（logistic/MLP 在多数检查点 AUROC 1.000，但只是唯一失败被特征排除，无统计意义）。因此**当前数据不足以判断跨范式迁移可行与否**，只能报告：在 20 条 × 1 次的样本上无法识别，需要扩大任务数/重复次数或增加失败样本后再做留一范式检验。
- 失败/限制：majority 在分组小折下的 OOF 常数分数会产生非 0.5 的 AUROC（折间基准率不同），只作对照；检查点按完整轨迹长度回看，不是在线部署触发器；固定 `deepseek-chat` / 中文任务 / `max_steps=12`，不可外推。

复现 Phase 2：
```powershell
python -m forecast.run_phase2 --runs-dir runs --dataset-out runs/phase2_features.jsonl --out reports/phase2_results.json
```

## 边界（不是这个项目要做的事）

- 不是训模型，不是造新范式。
- **不做"运行中切换范式"**。先把这个测准；若有余力，再作为附录实验。
- Phase 2 已按 `docs/PHASE2_PLAN.md` 做过一版探索性检验：同范式内可观测轨迹特征早期失败预警 + 跨范式迁移探索；不宣称原创方法或必然正结果（结果见上节与 `reports/phase2_results.json`）。Phase 3 才引入 LangChain / AutoGen 做框架对照（可选、后置）。

## 环境与技术栈（已确定）

- 环境：Windows + PowerShell；Python 3.13.9（全局解释器，暂无 venv）
- Phase 1（本阶段）：Python 标准库 + `openai 3.69.1`（DeepSeek OpenAI 兼容接口）+ `pytest 9.2.0`
- Phase 2：`numpy 2.3.5`、`pandas 3.1.2`、`scikit-learn 1.10.0`、`torch 2.15.0`
- Phase 3（后置，当前未安装）：LangChain / LangGraph / AutoGen
- 配置：项目根目录 `.env`（不提交）：`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL=https://api.deepseek.com`、`MODEL=deepseek-chat`、`MAX_STEPS=12`
- 数据与记录：任务集 JSONL；每次 run 的 trace 写 JSON 到 `runs/`（不入库）；无数据库、无 Web UI、无 Docker
- 依赖文件：`requirements.txt`（Phase 1）、`requirements-ml.txt`（Phase 2）

## 目录

```
agent-paradigm-eval/
  README.md                  ← 本文件（就是报告）
  AGENTS.md                  ← 给 AI 编码代理看的工程手册
  docs/paradigm-spec.md      ← 三种范式的实现规格
  docs/NEXT_WORK_PROMPT.md   ← MVP 阶段工作提示词（历史）
  docs/PHASE2_PLAN.md        ← Phase 2 预注册计划、特征与评估口径
  tasks/README.md            ← 任务格式与三桶说明
  tasks/tasks.jsonl          ← 20 条任务（7 no_tool + 7 one_lookup + 6 code_fix）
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
  eval/grade.py              ← 独立判分脚本
  eval/run.py                ← 运行 runner
  reports/phase2_results.json← Phase 2 探索性评估结果（入库）
  pytest.ini                 ← pytest testpaths=tests
  tests/                     ← 单元测试
  runs/                      ← trace 与结果表（不入库）
  notes/failures.md          ← 失败记录
  requirements.txt / requirements-ml.txt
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
# 在项目根目录创建 .env，内容参考 config.example.env（不要把 .env 提交）
python -m pytest -q
python -m eval.run --tasks tasks/tasks.jsonl --paradigms cot,react,plan
```

> `eval.run` 已实现并跑通 20 条任务 × 3 范式；`python -m pytest -q` 当前 19 个测试全部通过。Phase 2 另需安装 `requirements-ml.txt`。

## 下一步

Phase 1（MVP + M2 20 条基线）与 Phase 2 探索性一版已完成。剩余可选项：扩大 Phase 2 任务/失败样本与重复次数（当前 ReAct/Plan 各仅 1 个失败，跨范式迁移不可判定），以及可选的 Phase 3（LangChain / LangGraph / AutoGen 框架对照）。
