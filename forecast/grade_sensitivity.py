"""Strict exact vs numeric-normalized grading sensitivity analysis.

The primary label uses the task's original exact grader. This script reports
how many labels change if numeric answers are compared by numeric value
(e.g. 42.5 vs 42.50) instead of strict string equality. It does not alter
the primary results.
"""

from __future__ import annotations

import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from eval.grade import normalize_exact
from .dataset import load_payloads, load_payloads_with_repeats

PARADIGMS = ("cot", "react", "plan")


def numeric_equal(answer: Any, expected: Any) -> bool:
    """Return True when both values are finite numbers with equal value."""
    try:
        a = Decimal(str(answer).strip())
        b = Decimal(str(expected).strip())
    except (InvalidOperation, ValueError):
        return False
    if not a.is_finite() or not b.is_finite():
        return False
    return a == b


def load_task_map(paths: list[str | Path]) -> dict[str, dict[str, Any]]:
    tasks: dict[str, dict[str, Any]] = {}
    for path in paths:
        task_path = Path(path)
        if not task_path.exists():
            continue
        for line in task_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                task = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(task, dict) and task.get("id"):
                tasks[str(task["id"])] = task
    return tasks


def evaluate_grade_sensitivity(
    runs_dir: str | Path,
    task_paths: list[str | Path] | None = None,
    *,
    temperature: float | None = None,
    all_repeats: bool = False,
) -> dict[str, Any]:
    tasks = load_task_map(task_paths or [])
    if all_repeats:
        payloads_all = load_payloads_with_repeats(
            runs_dir,
            temperature=temperature if temperature is not None else 0.0,
        )
    else:
        payloads_all = load_payloads(runs_dir)
    payloads = [p for p in payloads_all if p.get("paradigm") in PARADIGMS]
    summary: dict[str, dict[str, Any]] = {
        name: {"n_exact_tasks": 0, "n_strict_success": 0, "n_numeric_success": 0, "flipped_n": 0}
        for name in PARADIGMS
    }
    flipped: list[dict[str, Any]] = []
    for payload in payloads:
        paradigm = str(payload.get("paradigm"))
        task_id = str(payload.get("task_id"))
        task = tasks.get(task_id)
        if task is None and isinstance(payload.get("task"), dict):
            task = payload["task"]
        if not task or task.get("grader") != "exact" or "expected" not in task:
            continue
        result = payload.get("result") or {}
        answer = result.get("answer", "")
        expected = task.get("expected", "")
        strict_success = normalize_exact(answer) == normalize_exact(expected)
        numeric_success = strict_success or numeric_equal(answer, expected)
        info = summary.setdefault(
            paradigm,
            {"n_exact_tasks": 0, "n_strict_success": 0, "n_numeric_success": 0, "flipped_n": 0},
        )
        info["n_exact_tasks"] += 1
        info["n_strict_success"] += int(strict_success)
        info["n_numeric_success"] += int(numeric_success)
        if numeric_success and not strict_success:
            info["flipped_n"] += 1
            flipped.append(
                {
                    "task_id": task_id,
                    "paradigm": paradigm,
                    "answer": str(answer),
                    "expected": str(expected),
                    "reason": "numeric_equal_but_strict_string_diff",
                }
            )
    return {
        "runs_dir": str(runs_dir),
        "task_paths": [str(p) for p in (task_paths or [])],
        "summary": summary,
        "flipped": flipped,
        "note": (
            "Sensitivity only; primary labels in reports/phase2_results.json "
            "still use the task's strict exact grader."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs-dir", default="runs")
    parser.add_argument("--tasks", nargs="+", default=["tasks/tasks.jsonl", "tasks/hard_tasks.jsonl"])
    parser.add_argument("--out", default="reports/grade_sensitivity.json")
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--all-repeats", action="store_true")
    args = parser.parse_args()
    result = evaluate_grade_sensitivity(
        args.runs_dir,
        args.tasks,
        temperature=args.temperature,
        all_repeats=args.all_repeats,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print("flipped:", len(result["flipped"]))
    for item in result["flipped"]:
        print(
            f"  {item['paradigm']:5} {item['task_id']}: answer={item['answer']!r} "
            f"expected={item['expected']!r}"
        )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
