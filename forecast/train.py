"""Fit and save small PyTorch risk models for Phase 2 demonstration.

These artifacts are trained on the current run set for a loadable predictor demo;
the honest generalisation numbers are the grouped-CV results in reports/phase2_results.json.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .dataset import build_dataset, load_payloads
from .evaluate import TorchMLP, _rows_xy
from .features import FEATURE_NAMES


def train_mlp(
    rows: list[dict],
    paradigm: str,
    checkpoint: str,
    out_dir: str | Path,
    epochs: int = 150,
    seed: int = 0,
) -> Path:
    subset = [
        row
        for row in rows
        if row["paradigm"] == paradigm and row["checkpoint"] == checkpoint
    ]
    if not subset:
        raise ValueError(f"no rows for paradigm={paradigm!r} checkpoint={checkpoint!r}")
    X, y = _rows_xy(subset)
    if len(set(y.tolist())) < 2:
        raise ValueError(
            f"need both classes to fit; {paradigm}:{checkpoint} has labels {sorted(set(y.tolist()))}"
        )
    model = TorchMLP(seed=seed, epochs=epochs)
    model.fit(X, y)
    assert model.model_ is not None and model.mean_ is not None and model.std_ is not None
    artifact = {
        "format": "phase2_mlp_v1",
        "feature_names": list(FEATURE_NAMES),
        "paradigm": paradigm,
        "checkpoint": checkpoint,
        "hidden": int(model.hidden),
        "mean": model.mean_.astype("float32").tolist(),
        "std": model.std_.astype("float32").tolist(),
        "state_dict": model.model_.state_dict(),
        "n_train": len(subset),
        "n_positive": int(y.sum()),
        "seed": seed,
        "epochs": epochs,
    }
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"phase2_mlp_{paradigm}_{checkpoint}.pt"
    import torch

    torch.save(artifact, path)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and save Phase 2 MLP risk models.")
    parser.add_argument("--runs-dir", default="runs")
    parser.add_argument("--out-dir", default="reports")
    parser.add_argument("--configs", default="cot:last,react:p25,plan:p50")
    parser.add_argument("--epochs", type=int, default=150)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    payloads = load_payloads(args.runs_dir)
    bare = [p for p in payloads if p.get("paradigm") in ("cot", "react", "plan")]
    rows = build_dataset(bare)
    for item in args.configs.split(","):
        paradigm, checkpoint = item.split(":", 1)
        path = train_mlp(
            rows,
            paradigm.strip(),
            checkpoint.strip(),
            args.out_dir,
            epochs=args.epochs,
            seed=args.seed,
        )
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
