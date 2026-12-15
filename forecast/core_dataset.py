"""Build core-innovation rows: dual labels + event-level observable features."""

from __future__ import annotations

from typing import Any

from .core_labels import normalized_success, strict_success
from .features import ALL_CHECKPOINTS, build_rows_for_payload, extract_event_features


def build_core_dataset(
    payloads: list[dict[str, Any]],
    tasks: dict[str, dict[str, Any]],
    checkpoints: tuple[str, ...] = ALL_CHECKPOINTS,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for payload in payloads:
        task_id = str(payload.get("task_id", ""))
        task = tasks.get(task_id)
        if task is None and isinstance(payload.get("task"), dict):
            task = payload["task"]
        strict = strict_success(payload)
        normalized = normalized_success(payload, task)
        result = payload.get("result") or {}
        trace = result.get("trace") or []
        config = payload.get("config") or {}
        max_steps = int(config.get("max_steps") or 12)
        for row in build_rows_for_payload(payload, checkpoints):
            row["success_strict"] = strict
            row["label_strict"] = 0 if strict else 1
            row["success"] = normalized
            row["label"] = 0 if normalized else 1
            row["label_flipped"] = bool(strict != normalized)
            row["label_source"] = "normalized_numeric_exact" if normalized != strict else "strict_or_non_numeric"
            row["features"].update(
                extract_event_features(trace, int(row["prefix_steps"]), max_steps)
            )
            rows.append(row)
    return rows
