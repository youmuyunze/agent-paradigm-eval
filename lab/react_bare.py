"""ReAct: Thought / Action / Observation loop until finish or max_steps."""

from __future__ import annotations

import os
import time

from lab.common import (
    SHARED_SYSTEM_PREFIX,
    TOOLS_HELP,
    add_flag,
    execute_tool_action,
    new_result,
    parse_action,
    parse_finish_value,
    record_usage,
)

SYSTEM_PROMPT = (
    SHARED_SYSTEM_PREFIX
    + "\n\n"
    + TOOLS_HELP
    + "\n\n每一轮只输出一个 Action。格式严格如下：\n"
    + "Thought: <简短思考>\n"
    + "Action: <tool_name>(<JSON 参数>)\n"
    + "或最终回答：\n"
    + "Action: finish(<答案>)\n"
    + "你会收到 `Observation: ...`。"
)

FORMAT_HINT = (
    'ERROR: 没有找到合法的 Action 行。请严格输出：'
    'Action: tool_name({"path": "..."}) 或 Action: finish(<答案>)。'
)


def run(task: dict, tools: dict, llm) -> dict:
    result = new_result()
    started = time.perf_counter()
    max_steps = int(task.get("max_steps") or os.environ.get("MAX_STEPS", "12") or 12)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task["prompt"]},
    ]

    last_action_key = None
    finished = False
    last_parse_failed = False

    for step in range(1, max_steps + 1):
        response = llm.chat(messages)
        content = response.content or ""
        result["steps"] = step
        record_usage(result, response)
        result["trace"].append(
            {"type": "thought", "content": content, "tokens": response.completion_tokens}
        )

        action = parse_action(content)
        if action is None:
            last_parse_failed = True
            add_flag(result, "format_error")
            result["trace"].append({"type": "observation", "content": FORMAT_HINT, "tokens": 0})
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": f"Observation: {FORMAT_HINT}"})
            continue

        name, raw_args = action
        result["trace"].append(
            {"type": "action", "content": f"{name}({raw_args})", "tokens": 0}
        )

        if name == "finish":
            answer = parse_finish_value(raw_args)
            result["answer"] = answer
            result["trace"].append({"type": "answer", "content": answer, "tokens": 0})
            result["failure_label"] = ""
            last_parse_failed = False
            finished = True
            break

        action_key = f"{name}:{raw_args.strip()}"
        if action_key == last_action_key:
            add_flag(result, "repeated_action")
        last_action_key = action_key

        observation = execute_tool_action(name, raw_args, tools)
        last_parse_failed = False
        result["trace"].append({"type": "observation", "content": observation, "tokens": 0})
        messages.append({"role": "assistant", "content": content})
        messages.append({"role": "user", "content": f"Observation: {observation}"})

    if not finished:
        result["failure_label"] = "format_error" if last_parse_failed else "max_steps"

    result["wall_seconds"] = time.perf_counter() - started
    return result
