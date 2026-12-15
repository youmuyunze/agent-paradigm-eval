"""Shared helpers for the three bare paradigm implementations."""

from __future__ import annotations

import json
import re
from typing import Any

SHARED_SYSTEM_PREFIX = (
    "你是一个严谨的解题助手。请直接完成用户任务；不要编造工具结果。"
)

TOOLS_HELP = """可用工具（Action 中使用工具名和 JSON 参数）：
- read_file: 参数 {"path": "..."}，读取工作目录内的文本文件
- list_dir: 参数 {"path": "."}，列出目录内容
- write_file: 参数 {"path": "...", "content": "..."}，写文件
- run_test: 参数 {"path": "."}，在工作目录运行 pytest"""

_ACTION_RE = re.compile(r"(?im)^\s*Action\s*:\s*(.+?)\s*$")
_CALL_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*$", re.S)


def new_result() -> dict:
    return {
        "success": False,
        "answer": "",
        "trace": [],
        "steps": 0,
        "tokens_prompt": 0,
        "tokens_completion": 0,
        "wall_seconds": 0.0,
        "failure_label": "",
        "flags": [],
    }


def record_usage(result: dict, response: Any) -> None:
    result["tokens_prompt"] += int(getattr(response, "prompt_tokens", 0) or 0)
    result["tokens_completion"] += int(getattr(response, "completion_tokens", 0) or 0)


def add_flag(result: dict, flag: str) -> None:
    if flag and flag not in result["flags"]:
        result["flags"].append(flag)


def parse_final(text: str) -> str | None:
    """Return the answer from the last non-empty `FINAL: <answer>` line."""
    for value in reversed(re.findall(r"(?im)^\s*FINAL\s*:\s*(.*?)\s*$", text or "")):
        if value.strip():
            return value.strip()
    return None


def parse_action(text: str) -> tuple[str, str] | None:
    """Parse the first `Action: name(args)` line into (name, raw_args)."""
    match = _ACTION_RE.search(text or "")
    if match is None:
        return None
    call = _CALL_RE.match(match.group(1))
    if call is None:
        return None
    return call.group(1).lower(), call.group(2).strip()


def parse_finish_value(raw: str) -> str:
    """Get the final answer payload out of `finish(...)`."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        value = json.loads(raw)
    except Exception:
        return raw
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and "answer" in value:
        return str(value["answer"])
    if isinstance(value, (int, float, bool)):
        return str(value)
    return raw


def execute_tool_action(name: str, raw_args: str, tools: dict) -> str:
    """Run one parsed tool action and always return an Observation string."""
    if name not in tools:
        return f"ERROR: unknown tool `{name}`. Available tools: {', '.join(sorted(tools))}"

    raw = (raw_args or "").strip()
    args: list = []
    kwargs: dict = {}
    if raw:
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            return (
                f"ERROR: invalid JSON arguments for `{name}`: {exc}. "
                f'Example: {name}({{"path": "..."}})'
            )
        if isinstance(value, dict):
            kwargs = value
        elif isinstance(value, list):
            args = value
        else:
            args = [value]

    try:
        output = tools[name](*args, **kwargs)
    except Exception as exc:  # bad kwargs or a tool bug
        return f"ERROR: `{name}` failed: {type(exc).__name__}: {exc}"
    return str(output)


def extract_plan(text: str) -> list[dict]:
    """Parse a planner JSON array (tolerating markdown fences)."""
    if not text or not text.strip():
        raise ValueError("empty planner output")

    stripped = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", stripped, re.S | re.I)
    if fence:
        stripped = fence.group(1).strip()

    candidates = [stripped]
    left, right = stripped.find("["), stripped.rfind("]")
    if left != -1 and right > left:
        candidates.append(stripped[left : right + 1])

    data = None
    last_error = None
    for candidate in candidates:
        try:
            data = json.loads(candidate)
            break
        except Exception as exc:
            last_error = exc
    if data is None:
        raise ValueError(f"plan is not valid JSON: {last_error}")

    if isinstance(data, dict) and isinstance(data.get("steps"), list):
        data = data["steps"]
    if not isinstance(data, list):
        raise ValueError("plan must be a JSON array")

    plan: list[dict] = []
    for index, item in enumerate(data, start=1):
        if isinstance(item, str):
            goal = item.strip()
            if not goal:
                raise ValueError(f"empty goal at step {index}")
            plan.append({"id": index, "goal": goal})
            continue
        if not isinstance(item, dict):
            raise ValueError(f"plan item {index} must be an object or string")
        goal = (
            item.get("goal")
            or item.get("step")
            or item.get("description")
            or item.get("task")
        )
        if not goal:
            raise ValueError(f"plan item {index} missing goal")
        plan.append({"id": item.get("id", index), "goal": str(goal).strip()})
    return plan
