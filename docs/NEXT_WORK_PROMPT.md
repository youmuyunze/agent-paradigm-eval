# 接下来的工作提示词（可直接粘贴给 AI 编码代理）

> 使用方法：在项目目录 `C:\Users\DELL\Documents\deepseek-harness\default-workspace\agent-paradigm-eval-20261214` 里开一个 AI 编码会话，把下面“提示词正文”整段粘贴进去。

---

## 提示词正文

你是这个项目的 AI 编码代理。项目是 `agent-paradigm-eval`：在固定模型、固定任务集、固定工具体系下，量化 CoT / ReAct / Plan-and-Execute 三种推理范式的成功率、token、耗时和失败模式。我要用它练手并放到 GitHub 上（仓库 `https://github.com/youmuyunze/agent-paradigm-eval`，当前在 `main` 分支）。

### 第一步：先读文件，不要直接动手

开始前先读：

- `README.md`
- `AGENTS.md`
- `docs/paradigm-spec.md`
- `tasks/README.md`
- `tasks/tasks.jsonl`
- `config.example.env`
- `docs/NEXT_WORK_PROMPT.md`（本文件）

读完先用 5 行以内说明你现在理解的现状和下一步计划，然后开始执行。**每次修改文件前先用一句话说明要改什么、为什么；不要让我确认才动手，但也不能不解释就改。**

### 项目阶段（严格按顺序，不要跳）

- **Phase 1（现在做）**：三范式裸实现 + 统一工具 + 自动判分 + runner。先让 3 条种子题（`tasks/tasks.jsonl`）的 3 种范式都跑通，trace 落到 `runs/`，出一张结果表。
- **Phase 2（Phase 1 跑通后再做）**：只用可观测轨迹特征（共享特征：token 增长比、步数比、动作重复/循环、工具错误率、模型自报置信等）做“同范式内”的早期失败预警；再探索性做跨 CoT/ReAct/Plan-and-Execute 的迁移检验（留一范式法）。跨范式迁移结果未知，**不要宣称一定成功，也不要吹“首次/原创”**；负结果也要如实记录。
- **Phase 3（可选，后置）**：用 LangChain / LangGraph / AutoGen 做框架版对照；不要再新建一个项目，也不要拆成好几个无关 demo。

### 已确定的环境配置（不要重新猜）

- 工作目录：`C:\Users\DELL\Documents\deepseek-harness\default-workspace\agent-paradigm-eval-20261214`
- 系统与 shell：Windows + PowerShell
- Python：3.13.9（全局解释器 `python`，当前没有 venv）
- 已安装并验证：`openai 3.69.1`、`pytest 9.2.0`；`numpy 2.3.5`、`pandas 3.1.2`、`scikit-learn 1.10.0`、`torch 2.15.0` 也已安装
- **当前未安装**：`langchain`、`langgraph`、`autogen`、`autogen-agentchat`、`sentence-transformers`、`python-dotenv`。Phase 1 不需要它们；框架在 Phase 3 再装。
- 配置文件：项目根目录有 `.env`（已在 `.gitignore`，永不提交），变量为：
  - `DEEPSEEK_API_KEY=<已配置>`
  - `DEEPSEEK_BASE_URL=https://api.deepseek.com`
  - `MODEL=deepseek-chat`
  - `MAX_STEPS=12`
- `.env` 已用 `deepseek-chat` 做过一次最小 chat completion 验证，返回 OK。**永远不要把 key 打印到输出、写进代码或提交到 Git。**
- 模型调用：OpenAI 兼容接口，`base_url=https://api.deepseek.com`，模型 `deepseek-chat`，`temperature=0`；token 用量取 API 返回的 `usage`。
- Git：`origin` 为 `https://github.com/youmuyunze/agent-paradigm-eval.git`；每次改动一个 commit，信息动词开头。

### 已确定的技术栈（不要再纠结选型）

- **Phase 1**：Python 标准库（`json`、`argparse`、`pathlib`、`subprocess`、`tempfile`、`shutil`、`time`、`dataclasses` 等）+ `openai` + `pytest`。任务集用 JSONL，trace 用 JSON，不用数据库、不用 Web UI、不用 Docker。
- **工具实现**：`read_file` / `list_dir` / `write_file` / `run_test` 四种，三种范式共用同一套实现。每个任务运行时把工作目录绑定到该任务的 workspace（`code_fix` 要复制 `repo` 到临时目录，跑完不污染原仓库）；`run_test` 用 `subprocess` 跑 pytest 并加超时；文件工具禁止路径逃出工作目录。
- **Phase 2**：`numpy` / `pandas` / `scikit-learn` / `torch`。特征从 trace 抽取；评估按任务分组划分 + bootstrap 置信区间；不要求 GPU。
- **Phase 3**：LangChain / LangGraph / AutoGen 仅做框架对照；Phase 1 的 `lab/*_bare.py` **严禁 import 这些框架**。
- 依赖记录：`requirements.txt`（Phase 1）和 `requirements-ml.txt`（Phase 2）；不要引入未在本文中列出的重型依赖。

### 目录与接口约定

目标结构（可以细分内部文件，但保持这个骨架）：

```text
lab/
  __init__.py
  llm.py              # 读取 .env，封装 deepseek-chat 调用，返回文本 + prompt/completion token
  tools.py            # 共享工具：read_file / list_dir / write_file / run_test
  cot_bare.py         # 实现 run(task, tools, llm) -> dict
  react_bare.py       # 同上
  plan_bare.py        # 同上
eval/
  __init__.py
  grade.py            # 独立判分：exact / pytest / script
  run.py              # 命令行 runner：跑任务×范式，写 runs/*.json，打印汇总表
tests/                # 关键逻辑单元测试
runs/                 # 运行输出（已被 .gitignore 忽略）
```

- `run(task, tools, llm) -> dict` 返回字段**必须**符合 `docs/paradigm-spec.md` 第 0 节：`success` / `answer` / `trace` / `steps` / `tokens_prompt` / `tokens_completion` / `wall_seconds` / `failure_label`。
- `trace` 里每步包含 `type`（`thought` / `action` / `observation` / `plan` / `answer`）、`content`、`tokens`。
- 三种范式必须共用同一题面、同一模型、同一工具集、同一 `max_steps=12`；判分不依赖模型自评。
- 范式行为严格按 `docs/paradigm-spec.md`：CoT 单次调用不调工具；ReAct 循环 `Thought/Action/Observation` 直到 `finish(answer)`；Plan-and-Execute 先 planner 出 JSON 步骤清单再逐步 executor 执行，v1 不做重规划。
- 每次 run 写一个 JSON 到 `runs/`，文件名包含时间、任务 id、范式；记录完整 trace、配置和结果。命令行入口约定为：
  - `python -m eval.run --tasks tasks/tasks.jsonl --paradigms cot,react,plan`

### 这一轮的执行顺序（MVP，先做完再报告）

1. 写 `lab/llm.py`、`lab/tools.py`、`lab/__init__.py`、`eval/__init__.py`。
2. 写 `lab/cot_bare.py`、`lab/react_bare.py`、`lab/plan_bare.py`。
3. 写 `eval/grade.py` 和 `eval/run.py`。
4. 补最小单元测试（至少有判分器、路径安全、ReAct 动作解析；`python -m pytest -q` 必须全绿）。
5. 用 3 条种子题 × 3 种范式真实跑一遍，确认 `runs/` 有 trace、结果表能打印出来，token 和步数在汇总里能看到。
6. 把结果表（当前 3 条种子题）+ 运行方式写回 `README.md` 的对应小节；把遇到的问题记录到 `notes/failures.md`。
7. 最后向我汇报：改了哪些文件、测试是否通过、跑出来的表和失败现象。**Phase 1 没完全做完前不要开始 Phase 2。**

### 硬规则

1. 裸实现不得 import langchain / autogen / langgraph；框架只在 Phase 3 用。
2. 三种范式共用同一套工具函数、同一模型、同一 `max_steps`。
3. 判分脚本独立于范式，禁止用模型自评。
4. 每次 run 必须把 trace 写 JSON 到 `runs/`，记录 token、耗时、步数、failure_label。
5. 任何时候不把 API key 写进仓库文件、日志或聊天输出；`.env` 只在本地。
6. 先跑通、再优化；不要把 v1 复杂化。
7. 每次修改前先说明要做什么；不要问“要不要继续”，直接按本提示词推进；遇到真正阻塞或规格冲突时记录在 `notes/failures.md` 并告诉我。
