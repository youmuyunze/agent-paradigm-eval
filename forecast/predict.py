"""Load a saved Phase 2 MLP model and score one run payload prefix."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .evaluate import TorchMLP
from .features import FEATURE_NAMES, build_rows_for_payload


def load_model(path: str | Path) -> tuple[dict, TorchMLP]:
    import torch
    import torch.nn as nn

    artifact = torch.load(Path(path), map_location="cpu", weights_only=False)
    if artifact.get("feature_names") != list(FEATURE_NAMES):
        raise ValueError("artifact feature_names do not match this code version")
    hidden = int(artifact["hidden"])
    input_dim = len(FEATURE_NAMES)
    net = nn.Sequential(
        nn.Linear(input_dim, hidden),
        nn.ReLU(),
        nn.Linear(hidden, max(4, hidden // 2)),
        nn.ReLU(),
        nn.Linear(max(4, hidden // 2), 1),
    )
    net.load_state_dict(artifact["state_dict"])
    net.eval()
    model = TorchMLP(hidden=hidden, epochs=0)
    model.model_ = net
    model.mean_ = np.asarray(artifact["mean"], dtype=np.float32)
    model.std_ = np.asarray(artifact["std"], dtype=np.float32)
    return artifact, model


def score_payload(artifact: dict, model: TorchMLP, payload: dict) -> dict:
    checkpoint = str(artifact["checkpoint"])
    rows = build_rows_for_payload(payload, (checkpoint,))
    if not rows:
        raise ValueError("payload produced no feature row")
    row = rows[0]
    X = np.asarray(
        [[float(row["features"][name]) for name in FEATURE_NAMES]],
        dtype=np.float32,
    )
    risk = float(model.predict_proba(X).reshape(-1)[0])
    return {
        "task_id": payload.get("task_id"),
        "payload_paradigm": payload.get("paradigm"),
        "model_paradigm": artifact.get("paradigm"),
        "checkpoint": checkpoint,
        "prefix_steps": row.get("prefix_steps"),
        "risk": round(risk, 6),
        "note": "Exploratory demo model; use grouped-CV metrics in reports/phase2_results.json, not this single score.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score one Phase 2 run payload with a saved MLP.")
    parser.add_argument("--model", required=True, help="Path to reports/phase2_mlp_*.pt")
    parser.add_argument("--payload", required=True, help="Path to a runs/*.json payload")
    args = parser.parse_args()
    artifact, model = load_model(args.model)
    payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))
    print(json.dumps(score_payload(artifact, model, payload), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
