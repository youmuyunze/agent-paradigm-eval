# 项目总提示词：整体布局、项目事项与 MVP（可直接粘贴给 AI 编码代理）

> **历史说明（2026-12-15 更新）**：本文件写的是项目早期“三范式横评（数据底座）”阶段的 MVP 提示词；按用户后续纠正，项目 **MVP 核心**是“只用可观测轨迹特征做早期失败预警 + 预测器能否跨 CoT/ReAct/Plan 迁移”，见 `README.md` 与 `docs/PHASE2_PLAN.md`。本文件仅作历史参考。
>
> 用法：在项目目录 `C:\Users\DELL\Documents\deepseek-harness\default-workspace\agent-paradigm-eval-20261214` 打开 AI 编码会话，把下面“提示词正文”整段粘贴进去。
>
> 状态更新（2026-12-15）：Phase 1 MVP 与 M2 已完成（20 条任务 + 3 范式完整基线，结果见 `README.md`）；本提示词是 MVP 轮次的历史提示词，Phase 2 提示词待写。

---

## 提示词正文

你是这个项目的 AI 编码代理。先读完本提示词和下列文件，再开始动手：
`README.md`、`AGENTS.md`、`docs/paradigm-spec.md`、`tasks/README.md`、`tasks/tasks.jsonl`、`config.example.env`。

工作方式：
- 每次修改文件前先用一句话说明要改什么、为什么；不要不解释就改。
- 不要问“要不要继续”，按本提示词推进；遇到真正阻塞或规格冲突，记录到 `notes/failures.md` 并告诉我。
- 每个改动一个 commit，commit 信息动词开头。
- 不打印、不写进代码、不提交 API key；`.env` 只在本地。
- 先跑通、再优化；不做超出 MVP 范围的东西。

### 1. 项目一句话与目标

`agent-paradigm-eval`：固定模型（`deepseek-chat`）、固定任务集、固定工具，量化 **CoT / ReAct / Plan-and-Execute** 三种推理范式的成功率、token、耗时、步数和失败模式，并最终把结果代码和报告放到 GitHub（`https://github.com/youmuyunze/agent-paradigm-eval`，`main` 分支）。

项目总路线（按顺序，不跳）：
- **Phase 1（当前、MVP）**：三范式裸实现 + 共享工具 + 自动判分 + runner，先用 3 条种子题端到端跑通。
- **Phase 2（Phase 1 完成后）**：用轨迹的可观测特征做同范式内的早期失败预警；再做跨 CoT/ReAct/Plan 的迁移检验（留一范式法）。结果未知，不宣称“首次/原创”，负结果也如实记录。
- **Phase 3（可选、后置）**：用 LangChain / LangGraph / AutoGen 做框架版对照。

非目标（至少 MVP 不做）：训大模型、造新范式、运行中切换范式、数据库、Web UI、Docker、Phase 2/3 内容。

### 2. 整体布局

#### 2.1 分层

```text
任务层  tasks/tasks.jsonl + tasks/workspace/<id>/（题面、判分方式、测试夹具）
   ↓
执行层  lab/llm.py（模型调用）+ lab/tools.py（共享工具）+ lab/{cot,react,plan}_bare.py（三范式）
   ↓
判分层  eval/grade.py（独立判分：exact / pytest / script）
   ↓
记录层  eval/run.py → runs/<时间>_<task>_<范式>_r<次>.json（trace、指标）+ 终端汇总表
   ↓
分析层  （Phase 2）从 runs/ 的 trace 抽特征 → 训练/评估失败预警模型
```

#### 2.2 数据流

1. `eval/run.py` 读取 `tasks/tasks.jsonl`，逐任务、逐范式、逐重复次数运行。
2. 每个 run 准备独立工作目录：`code_fix` 把 `task["repo"]` 复制到临时目录（`shutil.copytree`），其它任务使用项目根目录；工具只允许在该工作目录内读写。
3. 构建 `tools` 字典和 `llm` 客户端，调用对应范式的 `run(task, tools, llm)`。
4. 范式内部调用 `deepseek-chat`，执行工具，累计 `tokens_prompt` / `tokens_completion`、步数、墙钟时间，返回统一结果字典。
5. runner 调用 `eval/grade.py` 独立判分，不信任模型自评。
6. runner 把完整结果写 JSON 到 `runs/`，并打印/汇总指标：`success_rate`、`avg_total_tokens`、`avg_cost`（可后续估算）、`avg_wall_seconds`、`avg_steps`、`failure_label` 分布。

#### 2.3 目录与职责（目标骨架）

```text
lab/
  __init__.py
  llm.py              # 读 .env；封装 DeepSeek OpenAI 兼容调用；返回 text + usage
  tools.py            # read_file / list_dir / write_file / run_test，绑定工作目录、防路径逃逸
  cot_bare.py         # CoT：一次调用、不用工具，输出 FINAL: <答案>
  react_bare.py       # ReAct：Thought/Action/Observation 循环，直到 finish(answer)
  plan_bare.py        # Plan-and-Execute：planner 出 JSON 步骤清单 → executor 逐步执行
eval/
  __init__.py
  grade.py            # 独立判分：exact（忽略大小写/首尾空白）、pytest（复制 repo 跑）、script
  run.py              # CLI runner：任务×范式×重复次数，写 runs/*.json，打印汇总表
tests/                # 至少：判分器、路径安全、ReAct 动作解析、Plan JSON 解析
runs/                 # 运行输出（已 .gitignore，不入库）
tasks/                # tasks.jsonl + workspace 夹具 + README
notes/failures.md     # 失败与异常记录
requirements.txt      # Phase 1 依赖
requirements-ml.txt   # Phase 2 依赖
```

#### 2.4 关键接口与约定

- 三个实现统一签名：`run(task: dict, tools: dict, llm) -> dict`。
- 返回字段必须符合 `docs/paradigm-spec.md` 第 0 节：`success`、`answer`、`trace`、`steps`、`tokens_prompt`、`tokens_completion`、`wall_seconds`、`failure_label`。
- `trace` 每步：`{"type": "thought|action|observation|plan|answer", "content": str, "tokens": int}`。
- 三种范式共用同一套工具、同一题面、同一模型、同一 `max_steps=12`。
- 工具签名约定（字符串输入/输出，错误返回 `"ERROR: ..."` 不直接抛出）：
  - `read_file(path)`；`list_dir(path=".")`；`write_file(path, content)`；`run_test(path=".")`。
- 模型调用：OpenAI 兼容接口，`base_url=https://api.deepseek.com`，模型 `deepseek-chat`，`temperature=0`；token 用量取 API 返回的 `usage`；单次请求设合理超时。
- 判分接口由你实现，建议 `grade(task, result, workdir) -> bool`。`code_fix` 的 `workdir` 是复制出来的临时仓库目录；`exact` 比较 `result["answer"]`；`script` 可后置。
- 每次 run 的 JSON 至少包含：时间、`task_id`、范式、模型配置、完整 `result`（含 trace 和指标）。
- 约定命令：
  - `python -m eval.run --tasks tasks/tasks.jsonl --paradigms cot,react,plan`
  - `python -m pytest -q`

### 3. 项目事项

#### 3.1 已完成

- 仓库、README、AGENTS、`docs/paradigm-spec.md`、`tasks/README.md` 已写好。
- `tasks/tasks.jsonl` 已有 3 条种子题（每桶 1 条）：`b1-001`（no_tool, exact, 33）、`b2-001`（one_lookup, exact, Q2）、`b3-001`（code_fix, pytest）。
- `.env` 已配置并验证过一次最小 chat completion；模型配置：`deepseek-chat`、`temperature=0`。
- 依赖与技术栈已确定（见 3.3），`docs/NEXT_WORK_PROMPT.md`（本文件）已写好。

#### 3.2 里程碑

- **M0（已完成）**：骨架、规格、种子题、环境配置。
- **M1（现在做，MVP）**：三范式裸实现 + 工具 + 判分 + runner + 单元测试 + 3 条种子题 × 3 范式跑通 + README 结果表。
- **M2**：任务集扩到 20 条（no_tool 7 / one_lookup 7 / code_fix 6），完善判分和夹具；跑完整基线；记录失败模式。
- **M3（Phase 2）**：特征抽取 + 同范式内失败预警模型（scikit-learn / PyTorch）+ 跨范式迁移探索实验；出指标表和报告。
- **M4（Phase 3，可选）**：LangChain / LangGraph / AutoGen 框架版对照。

#### 3.3 环境与技术栈（已确定）

- 工作目录：`C:\Users\DELL\Documents\deepseek-harness\default-workspace\agent-paradigm-eval-20261214`
- Windows + PowerShell；Python 3.13.9（全局 `python`，暂无 venv）。
- Phase 1：Python 标准库 + `openai 3.69.1` + `pytest 9.2.0`。任务集 JSONL，trace JSON；无数据库、无 Web UI、无 Docker。
- Phase 2：`numpy 2.3.5`、`pandas 3.1.2`、`scikit-learn 1.10.0`、`torch 2.15.0`。
- Phase 3（当前未安装）：LangChain / LangGraph / AutoGen。
- `.env` 变量：`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL=https://api.deepseek.com`、`MODEL=deepseek-chat`、`MAX_STEPS=12`；`.env` 已被 `.gitignore` 忽略。
- 测试的 `run_test` 用 `subprocess` 调 `pytest` 加超时；临时目录用 `tempfile.mkdtemp`，跑完清理；临时目录内忽略 `.git` / `__pycache__` / `.pytest_cache`。

#### 3.4 风险与注意

- API 费用：先跑 3×3，默认不重复；不要把 `max_steps` 调大；不要在调试时无限循环调用模型。
- 模型输出格式不稳：ReAct 动作和 Plan JSON 解析要容错，解析失败按 `failure_label` 记录，并把错误反馈给模型（按规格）。
- 公平性：三范式必须用同一题面、同一模型、同一工具、同一上限；判分脚本独立于范式。
- 只有 `code_fix` 需要临时代码目录；其它题不要污染仓库；`write_file` 不能写出工作目录。
- 不要把时间花在 Phase 2/3、UI、数据库、复杂重试和抽象上。

#### 3.5 交付与验收（MVP）

- [ ] `lab/`、`eval/`、`tests/` 按 2.3 结构实现，`python -m pytest -q` 全绿。
- [ ] 3 条种子题 × 3 范式真实跑通，`runs/` 产生 JSON 文件。
- [ ] 每个结果 JSON 含任务、范式、配置、`result`（trace + 指标）。
- [ ] 终端打印汇总表：每个范式 success_rate、平均 token、平均步数、平均耗时、failure_label 分布。
- [ ] README 更新“当前结果”和运行命令；`notes/failures.md` 记录问题。
- [ ] `git status` 不出现 `.env`、`runs/` 的意外入库；key 不泄漏。

### 4. MVP 版本的核心功能

**MVP 定义**：能在 3 条种子题上端到端跑通三种范式的“采样—执行—判分—记录—汇总”最小闭环。

核心功能：
1. **F1 任务加载与校验**：读取 JSONL，校验必填字段和判分类型；缺字段明确报错。
2. **F2 LLM 封装**：读取 `.env`，调用 `deepseek-chat`，返回文本和 usage token；配置可替换（不写死 key）。
3. **F3 共享工具**：`read_file` / `list_dir` / `write_file` / `run_test`；绑定任务工作目录；防路径逃逸；错误转成字符串 Observation。
4. **F4 CoT 裸实现**：单次调用、不用工具，输出 `FINAL: <答案>`；缺 FINAL 记 `format_error`。
5. **F5 ReAct 裸实现**：Thought → Action → Observation 循环，`Action: finish(answer)` 结束；解析失败回喂错误；连续相同 tool+参数记 `repeated_action` 但允许继续；到上限记 `max_steps`。
6. **F6 Plan-and-Execute 裸实现**：先让 planner 输出 JSON 步骤清单，再 executor 逐步执行；v1 不做重规划；解析失败/步骤失效按规格记录。
7. **F7 独立判分**：`exact`（忽略大小写/首尾空白）和 `pytest`（临时目录跑）、`script` 预留；绝不调用模型自评。
8. **F8 Runner 与记录**：命令行跑任务×范式，逐 run 写 JSON 到 `runs/`，汇总并打印结果表；支持 `--repeat` 但默认 1。
9. **F9 测试与文档**：单元测试覆盖判分、路径安全、动作/计划解析；README 可复现命令和第一张结果表。

MVP 明确不做：失败预警模型、跨范式迁移、框架版实现、20 条题扩充（留到 M2）、网格搜索、Web UI、数据库、Docker、运行中切换范式。

### 5. 这一轮的执行顺序（只做 MVP）

1. 读文件并回 5 行现状/计划（不是问你，只是汇报）。
2. 实现 `lab/llm.py`、`lab/tools.py`、`lab/__init__.py`、`eval/__init__.py`。
3. 实现 `lab/cot_bare.py`、`lab/react_bare.py`、`lab/plan_bare.py`。
4. 实现 `eval/grade.py`、`eval/run.py`。
5. 写单元测试：判分器、路径安全、ReAct 动作解析、Plan JSON 解析；跑 `python -m pytest -q` 必须全绿。
6. 真实跑 3 条种子题 × 3 范式一次；确认 `runs/` 有 9 个结果文件（或等价记录）且汇总表打印正确。
7. 更新 README 的结果节与运行命令，记录失败到 `notes/failures.md`，提交并汇报：改了哪些文件、测试结果、汇总表和失败现象。

**完成这一轮后就停下汇报，不要开始 Phase 2/M2。** 汇报内容：代码改了哪些文件、测试输出、9 次运行汇总表、失败标签统计、遇到的坑、下一步建议。
