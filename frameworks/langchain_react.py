"""Phase 3: ReAct-style tool-using agent via LangChain v1 `create_agent` (LangGraph runtime)."""

from __future__ import annotations

import os

from frameworks.langchain_common import make_langchain_model, run_langchain_agent

SYSTEM_PROMPT = (
    "你是一个严谨的解题助手。请直接完成用户任务；不要编造工具结果。"
    "你可以使用提供的工具：read_file、list_dir、write_file、run_test（需要时调用）。"
    "完成后你的最终回复只输出一行：FINAL: <最终答案>。"
    "若任务要求只回答某种格式，把该答案放在 FINAL 后面，不要多余解释。"
)


def run(task: dict, tools: dict, llm) -> dict:
    max_steps = int(task.get("max_steps") or os.environ.get("MAX_STEPS", "12") or 12)
    model = make_langchain_model(llm)
    return run_langchain_agent(model, tools, SYSTEM_PROMPT, task["prompt"], max_steps)
