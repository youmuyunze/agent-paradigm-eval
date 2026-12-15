"""CLI entry point for Phase 2 feature dataset and exploratory evaluation."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .dataset import build_dataset, load_payloads, write_dataset
from .evaluate import evaluate_transfer, evaluate_within_paradigm
from .features import CHECKPOINTS, FEATURE_NAMES

PARADIGMS = ("cot", "react", "plan")


def _fmt(value: float | None) -> str:
    return "NA" if value is None else f"{value:.3f}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 2 feature dataset and run exploratory evaluation.")
    parser.add_argument("--runs-dir", default="runs")
    parser.add_argument("--dataset-out", default="runs/phase2_features.jsonl")
    parser.add_argument("--out", default="reports/phase2_results.json")
    parser.add_argument("--n-splits", type=int, default=5)
    parser.add_argument("--epochs", type=int, default=150)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    payloads = load_payloads(args.runs_dir)
    rows = build_dataset(payloads)
    n_rows = write_dataset(rows, args.dataset_out)

    results: dict = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "runs_dir": str(args.runs_dir),
            "n_payloads": len(payloads),
            "n_rows": n_rows,
            "checkpoints": list(CHECKPOINTS),
            "feature_names": FEATURE_NAMES,
            "label": "1 = final failure (not result.success), 0 = success",
            "protocol": (
                "See docs/PHASE2_PLAN.md. Offline progress checkpoints; "
                "grouped 5-fold CV by task_id; only observable trace-prefix features; "
                "exploratory, 20 tasks x 3 paradigms x 1 run, no originality claim."
            ),
            "n_splits": args.n_splits,
            "seed": args.seed,
            "epochs": args.epochs,
            "limitations": [
                "Small sample: 20 tasks x 3 paradigms x 1 run; high variance.",
                "Checkpoints use final trajectory length (retrospective offline protocol).",
                "ReAct and Plan have only 1 failure each; cross-paradigm transfer nearly unidentifiable.",
                "DeepSeek-chat only; fixed Chinese task set; not generalizable to other models or frameworks.",
            ],
        },
        "within_paradigm": {},
        "cross_paradigm": {},
    }

    for paradigm in PARADIGMS:
        results["within_paradigm"][paradigm] = {}
        for checkpoint in CHECKPOINTS:
            results["within_paradigm"][paradigm][checkpoint] = evaluate_within_paradigm(
                rows,
                paradigm,
                checkpoint,
                n_splits=args.n_splits,
                seed=args.seed,
                epochs=args.epochs,
            )

    for checkpoint in CHECKPOINTS:
        results["cross_paradigm"][checkpoint] = {}
        for target in ("react", "plan"):
            results["cross_paradigm"][checkpoint][target] = {}
            for model_name in ("majority", "logistic", "mlp"):
                results["cross_paradigm"][checkpoint][target][model_name] = evaluate_transfer(
                    rows,
                    "cot",
                    target,
                    checkpoint,
                    model_name=model_name,
                    seed=args.seed,
                    epochs=args.epochs,
                )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Phase 2 dataset: {len(payloads)} payloads -> {n_rows} rows -> {args.dataset_out}")
    print("Within-paradigm (grouped CV):")
    for paradigm in PARADIGMS:
        for checkpoint in CHECKPOINTS:
            res = results["within_paradigm"][paradigm][checkpoint]
            parts = []
            for name in ("majority", "rule", "logistic", "mlp"):
                m = res["models"][name]["metrics"]
                parts.append(
                    f"{name}=AUROC {_fmt(m['auroc'])}, AUPRC {_fmt(m['auprc'])}, "
                    f"recall@10%FPR {_fmt(m['recall_at_10fpr'])}"
                )
            print(
                f"  {paradigm:5} {checkpoint:5} n={res['n']} pos={res['n_positive']} | "
                + " | ".join(parts)
            )
    print("Cross-paradigm (source=cot):")
    for checkpoint in CHECKPOINTS:
        for target in ("react", "plan"):
            for name in ("majority", "logistic", "mlp"):
                res = results["cross_paradigm"][checkpoint][target][name]
                m = res["metrics"]
                print(
                    f"  {checkpoint:5} {target:5} {name:8} n_pos={res.get('n_positive_target')} "
                    f"AUROC {_fmt(m['auroc'])} AUPRC {_fmt(m['auprc'])} "
                    f"recall@10%FPR {_fmt(m['recall_at_10fpr'])}"
                )
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
