"""Phase 3: Plan-and-Execute via LangChain planner + LangChain/LangGraph executor agent."""

from __future__ import annotations

import json
import os
import time

from frameworks.langchain_common import (
    content_text,
    make_langchain_model,
    message_usage,
    run_langchain_agent,
)
from lab.common import add_flag, extract_plan, new_result
from lab.plan_bare import PLANNER_SYSTEM

EXECUTOR_SYSTEM = (
    "你是一个严谨的解题助手，是 Executor，请按给定计划执行。"
    "你可以使用提供的工具：read_file、list_dir、write_file、run_test（需要时调用）；"
    "不要编造工具结果。完成后你的最终回复只输出一行：FINAL: <最终答案>。"
    "若任务要求只回答某种格式，把该答案放在 FINAL 后面，不要多余解释。"
)


def run(task: dict, tools: dict, llm) -> dict:
    max_steps = int(task.get("max_steps") or os.environ.get("MAX_STEPS", "12") or 12)
    started = time.perf_counter()
    model = make_langchain_model(llm)
    result = new_result()

    planner_response = model.invoke(
        [
            {"role": "system", "content": PLANNER_SYSTEM},
            {"role": "user", "content": task["prompt"]},
        ]
    )
    planner_prompt_tokens, planner_completion_tokens = message_usage(planner_response)
    raw_plan = content_text(getattr(planner_response, "content", ""))
    result["steps"] = 1
    result["tokens_prompt"] = planner_prompt_tokens
    result["tokens_completion"] = planner_completion_tokens
    result["planner_tokens_prompt"] = planner_prompt_tokens
    result["planner_tokens_completion"] = planner_completion_tokens
    result["trace"].append(
        {"type": "plan", "content": raw_plan, "tokens": planner_completion_tokens}
    )

    try:
        plan = extract_plan(raw_plan)
    except Exception as exc:
        result["failure_label"] = "plan_parse_error"
        add_flag(result, "plan_parse_error")
        result["trace"].append(
            {"type": "observation", "content": f"ERROR: plan_parse_error: {exc}", "tokens": 0}
        )
        result["wall_seconds"] = time.perf_counter() - started
        return result

    if not plan:
        result["failure_label"] = "plan_invalid"
        add_flag(result, "plan_invalid")
        result["wall_seconds"] = time.perf_counter() - started
        return result

    if max_steps <= 1:
        result["failure_label"] = "max_steps"
        add_flag(result, "max_steps")
        result["wall_seconds"] = time.perf_counter() - started
        return result

    plan_text = json.dumps(plan, ensure_ascii=False, indent=2)
    executor_prompt = (
        f"原始任务：{task['prompt']}\n\n执行计划：\n{plan_text}\n\n"
        "请按计划逐步执行，完成后输出 FINAL: <最终答案>。"
    )
    executor_result = run_langchain_agent(
        model, tools, EXECUTOR_SYSTEM, executor_prompt, max_steps - 1
    )

    result["trace"].extend(executor_result["trace"])
    result["steps"] = 1 + int(executor_result["steps"])
    result["tokens_prompt"] += int(executor_result["tokens_prompt"])
    result["tokens_completion"] += int(executor_result["tokens_completion"])
    result["executor_tokens_prompt"] = int(executor_result["tokens_prompt"])
    result["executor_tokens_completion"] = int(executor_result["tokens_completion"])
    result["answer"] = executor_result["answer"]
    result["failure_label"] = executor_result["failure_label"]
    result["flags"] = list(dict.fromkeys(result["flags"] + list(executor_result.get("flags", []))))
    result["wall_seconds"] = time.perf_counter() - started
    return result
