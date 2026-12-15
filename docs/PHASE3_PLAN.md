# Phase 3 计划：LangChain / LangGraph / AutoGen 框架对照

状态：2026-12-15 实现并运行基础 20 条任务对照。目标：在**同一批任务、同一模型、同一工具**下，把 Phase 1 的三个裸实现与对应框架版比较，回答“框架带来多少行为/成本差异”。

## 对照映射

| 对照项 | 裸实现 | 框架版 | 说明 |
|---|---|---|---|
| ReAct | `lab/react_bare.py` | `frameworks/langchain_react.py` | LangChain 1.x `create_agent`（运行在 LangGraph 上）的 tool-calling agent |
| Plan-and-Execute | `lab/plan_bare.py` | `frameworks/langchain_plan.py` | LangChain planner（`ChatOpenAI.invoke` + `extract_plan`）+ `create_agent` executor |
| ReAct（另一生态） | `lab/react_bare.py` | `frameworks/autogen_react.py` | AutoGen `AssistantAgent` + `FunctionTool` + `OpenAIChatCompletionClient` |

## 公平性与差异

相同：同一题面 `task["prompt"]`、同一模型 `deepseek-chat`、`temperature=0`、同一组四个工具（`read_file` / `list_dir` / `write_file` / `run_test`）、同一 `max_steps`（默认 12）、同一独立判分器 `eval/grade.py`。

不同（如实记录，不强行抹平）：
- 裸实现用自定义文本协议（`Thought / Action`、planner JSON）；框架版用其原生 tool-calling 协议与系统提示词。
- 框架版 trace 通过消息事件转换到同一 `result`/`trace` schema；LangChain 记录逐消息 usage，AutoGen 使用 `model_client.total_usage()` 记录总 token。
- 框架版步数=模型回合数（每个 tool-call 请求或 assistant 文本回合算一步）；`create_agent` 用流式输出监控并截断在 `max_steps` 附近；AutoGen 用 `max_tool_iterations=max_steps-1` + 最终文本兜底。
- 不比较“谁的 prompt 更聪明”；结论只适用于这套实现与默认提示词。

## 运行

```powershell
python -m pip install -r requirements-framework.txt
python -m eval.run --tasks tasks/tasks.jsonl --paradigms langchain_react,langchain_plan,autogen_react
```

结果 JSON 同样写入 `runs/`；Phase 2 的 `forecast` 默认只对裸实现三范式做特征/迁移分析（框架版作为 Phase 3 记录，不混入主表）。

## 已知限制

- 框架默认行为（自动 tool-calling、反思回合）会影响成功率/步数，不能把差异全部归因于“框架”。
- AutoGen 对 `deepseek-chat` 的模型信息是手动填写的 model_info，可能会产生模型映射 warning。
- 对照目前只跑基础 20 条（3 框架 × 20 = 60 runs），hard 28 条只用于 Phase 2 的失败样本扩充。
