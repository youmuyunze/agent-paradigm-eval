"""Dual-label logic for the core-innovation protocol.

Primary labels use numeric-normalized exact grading (42.5 == 42.50) and keep
the runner's pytest result; strict labels preserve the original exact result
for sensitivity analysis.
"""

from __future__ import annotations

from typing import Any

from eval.grade import normalize_exact
from .grade_sensitivity import load_task_map, numeric_equal

__all__ = ["strict_success", "normalized_success", "label_flip_summary", "load_task_map"]


def strict_success(payload: dict[str, Any]) -> bool:
    return bool((payload.get("result") or {}).get("success"))


def normalized_success(payload: dict[str, Any], task: dict[str, Any] | None) -> bool:
    strict = strict_success(payload)
    if strict:
        return True
    task = task or {}
    if task.get("grader") != "exact" or "expected" not in task:
        return False
    result = payload.get("result") or {}
    answer = str(result.get("answer", ""))
    expected = str(task.get("expected", ""))
    if normalize_exact(answer) == normalize_exact(expected):
        return True
    return bool(numeric_equal(answer, expected))


def label_flip_summary(
    payloads: list[dict[str, Any]],
    tasks: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    by_paradigm: dict[str, dict[str, int]] = {}
    flips: list[dict[str, Any]] = []
    for payload in payloads:
        paradigm = str(payload.get("paradigm", ""))
        task_id = str(payload.get("task_id", ""))
        task = tasks.get(task_id)
        if task is None and isinstance(payload.get("task"), dict):
            task = payload["task"]
        strict = strict_success(payload)
        normalized = normalized_success(payload, task)
        info = by_paradigm.setdefault(
            paradigm,
            {"n": 0, "strict_failure": 0, "normalized_failure": 0, "flipped_n": 0},
        )
        info["n"] += 1
        info["strict_failure"] += int(not strict)
        info["normalized_failure"] += int(not normalized)
        if strict != normalized:
            info["flipped_n"] += 1
            flips.append(
                {
                    "task_id": task_id,
                    "paradigm": paradigm,
                    "answer": str((payload.get("result") or {}).get("answer", "")),
                    "expected": str((task or {}).get("expected", "")),
                    "strict_success": strict,
                    "normalized_success": normalized,
                }
            )
    return {"by_paradigm": by_paradigm, "flipped": flips, "n_flipped": len(flips)}
