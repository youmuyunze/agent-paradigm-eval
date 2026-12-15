"""Observable trace-prefix features for Phase 2 failure forecasting.

Only information present in the agent trace prefix is used here. Labels,
final success, failure labels, hidden states and future events never enter
the feature vector.
"""

from __future__ import annotations

import math
from typing import Any

from lab.common import extract_plan

CHECKPOINTS = ("first", "p25", "p50", "p75", "last")
_RATIOS = {"p25": 0.25, "p50": 0.50, "p75": 0.75}

FEATURE_NAMES = [
    "progress_ratio",
    "tokens_latest",
    "tokens_cum",
    "token_growth_ratio",
    "n_tool_actions",
    "repeat_action_rate",
    "error_obs_rate",
    "format_hint_count",
    "step_done_count",
    "has_answer",
    "plan_parse_failed",
    "plan_step_count",
]

_ERROR_MARKERS = (
    "error",
    "traceback",
    "failed",
    "exception",
    "assert",
    "没有找到合法的 action",
    "无法识别",
    "plan_parse_error",
)
_FORMAT_MARKERS = (
    "没有找到合法的 action 行",
    "无法识别输出",
    "格式错误",
)


def split_trace_steps(trace: list[dict[str, Any]] | None) -> list[list[dict[str, Any]]]:
    """Split a flat trace into steps.

    A step starts at each ``thought`` or ``plan`` event; subsequent
    ``action`` / ``observation`` / ``answer`` events belong to that step.
    """
    steps: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] | None = None
    for event in trace or []:
        if not isinstance(event, dict):
            continue
        etype = str(event.get("type", ""))
        if etype in {"thought", "plan"}:
            if current is not None:
                steps.append(current)
            current = [event]
        else:
            if current is None:
                current = []
            current.append(event)
    if current is not None:
        steps.append(current)
    return steps


def checkpoint_steps(checkpoint: str, total_steps: int) -> int:
    """Return the prefix step count for a named checkpoint."""
    total = max(1, int(total_steps))
    if checkpoint == "first":
        return 1
    if checkpoint == "last":
        return total
    if checkpoint not in _RATIOS:
        raise ValueError(f"unknown checkpoint: {checkpoint}")
    return max(1, min(total, math.ceil(total * _RATIOS[checkpoint])))


def _event_text(event: dict[str, Any]) -> str:
    return str(event.get("content", ""))


def extract_features(
    trace: list[dict[str, Any]] | None,
    prefix_steps: int,
    max_steps: int = 12,
) -> dict[str, float]:
    """Extract the pre-registered observable feature vector from a trace prefix."""
    steps = split_trace_steps(trace)
    if not steps:
        steps = [[]]
    k = max(1, min(int(prefix_steps), len(steps)))
    prefix = steps[:k]

    step_tokens = [
        sum(int(event.get("tokens") or 0) for event in step if str(event.get("type", "")) in {"thought", "plan"})
        for step in prefix
    ]
    tokens_latest = step_tokens[-1] if step_tokens else 0
    tokens_cum = sum(step_tokens)
    if len(step_tokens) > 1:
        prev_mean = sum(step_tokens[:-1]) / float(len(step_tokens) - 1)
        token_growth_ratio = float(tokens_latest) / prev_mean if prev_mean > 0 else 1.0
    else:
        token_growth_ratio = 1.0

    events = [event for step in prefix for event in step]
    actions = [str(event.get("content", "")).strip() for event in events if event.get("type") == "action"]
    n_actions = len(actions)
    n_tool_actions = sum(1 for action in actions if not action.lower().startswith("finish"))
    repeat_count = n_actions - len(set(actions)) if actions else 0
    repeat_action_rate = repeat_count / float(n_actions) if n_actions else 0.0

    observations = [str(event.get("content", "")) for event in events if event.get("type") == "observation"]
    n_obs = len(observations)
    error_obs = 0
    format_hint_count = 0
    for content in observations:
        lowered = content.lower()
        if any(marker in lowered for marker in _ERROR_MARKERS):
            error_obs += 1
        if any(marker in lowered for marker in _FORMAT_MARKERS):
            format_hint_count += 1
    error_obs_rate = error_obs / float(n_obs) if n_obs else 0.0

    step_done_count = sum(1 for event in events if "step_done" in _event_text(event).lower())
    has_answer = 1.0 if any(
        event.get("type") == "answer" and str(event.get("content", "")).strip() for event in events
    ) else 0.0

    plan_parse_failed = 0.0
    plan_step_count = 0.0
    for event in events:
        if event.get("type") != "plan":
            continue
        try:
            plan = extract_plan(str(event.get("content", "")))
        except Exception:
            plan_parse_failed = 1.0
            plan_step_count = 0.0
        else:
            plan_step_count = float(len(plan))
    if any("plan_parse_error" in content.lower() for content in observations):
        plan_parse_failed = 1.0

    feature_map: dict[str, float] = {
        "progress_ratio": k / float(max(1, int(max_steps))),
        "tokens_latest": float(tokens_latest),
        "tokens_cum": float(tokens_cum),
        "token_growth_ratio": float(token_growth_ratio),
        "n_tool_actions": float(n_tool_actions),
        "repeat_action_rate": float(repeat_action_rate),
        "error_obs_rate": float(error_obs_rate),
        "format_hint_count": float(format_hint_count),
        "step_done_count": float(step_done_count),
        "has_answer": float(has_answer),
        "plan_parse_failed": float(plan_parse_failed),
        "plan_step_count": float(plan_step_count),
    }
    return {name: feature_map[name] for name in FEATURE_NAMES}


def build_rows_for_payload(
    payload: dict[str, Any],
    checkpoints: tuple[str, ...] = CHECKPOINTS,
) -> list[dict[str, Any]]:
    """Turn one run payload into one row per checkpoint."""
    result = payload.get("result") or {}
    trace = result.get("trace") or []
    steps = split_trace_steps(trace)
    total_steps = len(steps) if steps else max(1, int(result.get("steps") or 1))
    config = payload.get("config") or {}
    max_steps = int(config.get("max_steps") or 12)
    success = bool(result.get("success"))
    rows: list[dict[str, Any]] = []
    for checkpoint in checkpoints:
        prefix_steps = checkpoint_steps(checkpoint, total_steps)
        rows.append(
            {
                "task_id": str(payload.get("task_id", "")),
                "paradigm": str(payload.get("paradigm", "")),
                "run_timestamp": str(payload.get("timestamp", "")),
                "checkpoint": checkpoint,
                "prefix_steps": prefix_steps,
                "total_steps": total_steps,
                "label": 0 if success else 1,
                "success": success,
                "failure_label": result.get("failure_label"),
                "features": extract_features(trace, prefix_steps, max_steps),
            }
        )
    return rows
