"""Plan-and-Execute: planner JSON list, then step-by-step executor."""

from __future__ import annotations

import json
import os
import re
import time

from lab.common import (
    SHARED_SYSTEM_PREFIX,
    TOOLS_HELP,
    add_flag,
    execute_tool_action,
    extract_plan,
    new_result,
    parse_action,
    parse_finish_value,
    record_usage,
)

PLANNER_SYSTEM = (
    SHARED_SYSTEM_PREFIX
    + "\n\n你是 Planner，只负责制定计划，不调用工具。"
    + "\n请把任务拆成可执行的步骤，只输出一个 JSON 数组，不要输出其他文字或 markdown：\n"
    + '[{"id": 1, "goal": "..."}, {"id": 2, "goal": "..."}]\n'
    + "步骤控制在 1 到 6 步以内。"
)

EXECUTOR_SYSTEM = (
    SHARED_SYSTEM_PREFIX
    + "\n\n"
    + TOOLS_HELP
    + "\n\n你是 Executor，按计划逐步执行。每一步：\n"
    + "1. 需要工具时输出一行 `Action: <tool_name>(<JSON 参数>)`，然后等待 Observation。\n"
    + "2. 当前步骤做完时输出 `STEP_DONE`。\n"
    + "3. 全部做完并知道最终答案时输出 `Action: finish(<答案>)`。\n"
    + "必须严格使用上述格式。"
)

FORMAT_HINT = (
    "ERROR: 无法识别输出。请输出 Action: <tool>(<JSON参数>)、"
    "STEP_DONE 或 Action: finish(<答案>)。"
)
STEP_DONE_RE = re.compile(r"(?i)\bSTEP_DONE\b")


def run(task: dict, tools: dict, llm) -> dict:
    result = new_result()
    result.update(
        {
            "planner_tokens_prompt": 0,
            "planner_tokens_completion": 0,
            "executor_tokens_prompt": 0,
            "executor_tokens_completion": 0,
        }
    )
    started = time.perf_counter()
    max_steps = int(task.get("max_steps") or os.environ.get("MAX_STEPS", "12") or 12)

    # Phase 1: planner
    planner_messages = [
        {"role": "system", "content": PLANNER_SYSTEM},
        {"role": "user", "content": task["prompt"]},
    ]
    response = llm.chat(planner_messages)
    result["steps"] = 1
    record_usage(result, response)
    result["planner_tokens_prompt"] = response.prompt_tokens
    result["planner_tokens_completion"] = response.completion_tokens
    raw_plan = response.content or ""
    result["trace"].append(
        {"type": "plan", "content": raw_plan, "tokens": response.completion_tokens}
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

    # Phase 2: executor
    plan_text = json.dumps(plan, ensure_ascii=False, indent=2)
    messages = [
        {"role": "system", "content": EXECUTOR_SYSTEM},
        {
            "role": "user",
            "content": (
                f"原始任务：{task['prompt']}\n\n执行计划：\n{plan_text}\n\n"
                f"请开始第 {plan[0]['id']} 步：{plan[0]['goal']}"
            ),
        },
    ]

    current = 0
    finished = False
    last_parse_failed = False

    while result["steps"] < max_steps:
        response = llm.chat(messages)
        result["steps"] += 1
        record_usage(result, response)
        result["executor_tokens_prompt"] += response.prompt_tokens
        result["executor_tokens_completion"] += response.completion_tokens
        content = response.content or ""
        result["trace"].append(
            {"type": "thought", "content": content, "tokens": response.completion_tokens}
        )

        action = parse_action(content)
        if action is not None and action[0] == "finish":
            answer = parse_finish_value(action[1])
            result["answer"] = answer
            result["trace"].append(
                {"type": "action", "content": f"finish({action[1]})", "tokens": 0}
            )
            result["trace"].append({"type": "answer", "content": answer, "tokens": 0})
            result["failure_label"] = ""
            finished = True
            last_parse_failed = False
            break

        if action is not None:
            name, raw_args = action
            observation = execute_tool_action(name, raw_args, tools)
            result["trace"].append(
                {"type": "action", "content": f"{name}({raw_args})", "tokens": 0}
            )
            result["trace"].append(
                {"type": "observation", "content": observation, "tokens": 0}
            )
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": f"Observation: {observation}"})
            last_parse_failed = False
            continue

        if STEP_DONE_RE.search(content):
            last_parse_failed = False
            result["trace"].append({"type": "observation", "content": "STEP_DONE", "tokens": 0})
            messages.append({"role": "assistant", "content": content})
            if current < len(plan) - 1:
                current += 1
                step = plan[current]
                messages.append(
                    {
                        "role": "user",
                        "content": f"已记录 STEP_DONE。请开始第 {step['id']} 步：{step['goal']}",
                    }
                )
            else:
                messages.append(
                    {
                        "role": "user",
                        "content": "所有计划步骤已完成。请输出 Action: finish(<答案>)。",
                    }
                )
            continue

        last_parse_failed = True
        add_flag(result, "format_error")
        result["trace"].append({"type": "observation", "content": FORMAT_HINT, "tokens": 0})
        messages.append({"role": "assistant", "content": content})
        messages.append({"role": "user", "content": f"Observation: {FORMAT_HINT}"})

    if not finished:
        result["failure_label"] = "format_error" if last_parse_failed else "max_steps"

    result["wall_seconds"] = time.perf_counter() - started
    return result
