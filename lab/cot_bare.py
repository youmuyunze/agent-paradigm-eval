"""CoT: single model call, no tools."""

from __future__ import annotations

import time

from lab.common import SHARED_SYSTEM_PREFIX, new_result, parse_final, record_usage

SYSTEM_PROMPT = (
    SHARED_SYSTEM_PREFIX
    + "\n\n你现在只能用文字完成推理，不能调用工具。"
    + "\n请一步一步思考，最后一行必须写成 `FINAL: <答案>`"
    + "（FINAL 大写，冒号后是最终答案）。"
)


def run(task: dict, tools: dict, llm) -> dict:
    result = new_result()
    started = time.perf_counter()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task["prompt"]},
    ]
    result["prompt_messages"] = messages
    response = llm.chat(messages)
    raw = response.content or ""
    result["steps"] = 1
    record_usage(result, response)
    result["trace"].append(
        {"type": "thought", "content": raw, "tokens": response.completion_tokens}
    )

    answer = parse_final(raw)
    if answer is None:
        result["failure_label"] = "format_error"
        result["flags"].append("format_error")
    else:
        result["answer"] = answer
        result["trace"].append({"type": "answer", "content": answer, "tokens": 0})

    result["wall_seconds"] = time.perf_counter() - started
    return result
