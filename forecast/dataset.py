"""Load run payloads and build the Phase 2 feature dataset."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .features import CHECKPOINTS, build_rows_for_payload


def load_payloads(runs_dir: str | Path) -> list[dict[str, Any]]:
    """Load latest payload per (task_id, paradigm) from runs/*.json."""
    latest: dict[tuple[str, str], tuple[tuple[str, int, str], dict[str, Any]]] = {}
    for path in sorted(Path(runs_dir).glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        if not payload.get("task_id") or not payload.get("paradigm") or "result" not in payload:
            continue
        key = (str(payload.get("task_id")), str(payload.get("paradigm")))
        rank = (
            str(payload.get("timestamp", "")),
            int(payload.get("repeat", 0) or 0),
            path.name,
        )
        existing = latest.get(key)
        if existing is None or rank > existing[0]:
            latest[key] = (rank, payload)
    payloads = [item[1] for item in latest.values()]
    payloads.sort(key=lambda item: (str(item.get("paradigm", "")), str(item.get("task_id", ""))))
    return payloads


def payload_temperature(payload: dict[str, Any]) -> float:
    config = payload.get("config") if isinstance(payload.get("config"), dict) else {}
    try:
        return float(config.get("temperature", 0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def load_payloads_with_repeats(
    runs_dir: str | Path,
    *,
    temperature: float | None = None,
) -> list[dict[str, Any]]:
    """Load one latest payload per (task_id, paradigm, repeat).

    Used for controlled independent-repeat protocols. If `temperature` is given,
    only payloads whose config.temperature matches are included (within 1e-9).
    """
    latest: dict[tuple[str, str, int], tuple[tuple[str, str], dict[str, Any]]] = {}
    for path in sorted(Path(runs_dir).glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        if not payload.get("task_id") or not payload.get("paradigm") or "result" not in payload:
            continue
        if temperature is not None and abs(payload_temperature(payload) - float(temperature)) > 1e-9:
            continue
        key = (
            str(payload.get("task_id")),
            str(payload.get("paradigm")),
            int(payload.get("repeat", 0) or 0),
        )
        rank = (str(payload.get("timestamp", "")), path.name)
        existing = latest.get(key)
        if existing is None or rank > existing[0]:
            latest[key] = (rank, payload)
    payloads = [item[1] for item in latest.values()]
    payloads.sort(
        key=lambda item: (
            str(item.get("paradigm", "")),
            str(item.get("task_id", "")),
            int(item.get("repeat", 0) or 0),
        )
    )
    return payloads


def build_dataset(
    payloads: list[dict[str, Any]],
    checkpoints: tuple[str, ...] = CHECKPOINTS,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for payload in payloads:
        rows.extend(build_rows_for_payload(payload, checkpoints))
    return rows


def write_dataset(rows: list[dict[str, Any]], path: str | Path) -> int:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(rows)


def dataset_counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, dict[str, int]] = {}
    for row in rows:
        key = f"{row['paradigm']}:{row['checkpoint']}"
        bucket = counts.setdefault(key, {"n": 0, "n_positive": 0})
        bucket["n"] += 1
        bucket["n_positive"] += int(row.get("label", 0))
    return counts
