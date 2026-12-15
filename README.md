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

## 边界（不是这个项目要做的事）

- 不是训模型，不是造新范式。
- **不做"运行中切换范式"**。先把这个测准；若有余力，再作为附录实验。
- 后续阶段（Phase 2）在已有 trace 上做“可观测轨迹特征的早期失败预警”（同范式内），并探索性检验跨范式迁移；不宣称原创方法或必然正结果。Phase 3 才引入 LangChain / AutoGen 做框架对照。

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
  docs/NEXT_WORK_PROMPT.md   ← 下一阶段工作提示词（可直接粘贴给 AI 代理）
  tasks/README.md            ← 任务格式与三桶说明
  tasks/tasks.jsonl          ← 20 条任务（当前 3 条种子题）
  lab/llm.py                 ← DeepSeek 调用封装（待写）
  lab/tools.py               ← 共享工具（待写）
  lab/cot_bare.py            ← 待写
  lab/react_bare.py          ← 待写
  lab/plan_bare.py           ← 待写
  eval/grade.py              ← 判分脚本（待写）
  eval/run.py                ← 运行 runner（待写）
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

> `eval.run` 是约定的命令行入口，Phase 1 实现后才可运行。

## 下一步

见 `docs/NEXT_WORK_PROMPT.md`。
