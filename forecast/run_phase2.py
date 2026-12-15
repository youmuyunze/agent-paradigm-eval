"""MVP core entry point: observable-feature early failure warning and cross-paradigm transfer.

The MVP core answers two questions:
1. using only observable trace-prefix features, can early failure be warned?
2. can the predictor transfer across CoT / ReAct / Plan-and-Execute?

Historical filename (Phase 2); `forecast.run_mvp` is the preferred entry point.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .dataset import build_dataset, load_payloads, load_payloads_with_repeats, write_dataset
from .evaluate import evaluate_transfer, evaluate_within_paradigm
from .features import (
    ALL_CHECKPOINTS,
    CHECKPOINTS,
    FEATURE_NAMES,
    ONLINE_CHECKPOINTS,
    OUTCOME_ADJACENT_FEATURES,
    PRIMARY_FEATURE_NAMES,
)

PARADIGMS = ("cot", "react", "plan")


def _fmt(value: float | None) -> str:
    return "NA" if value is None else f"{value:.3f}"


def _bucket_of(payload: dict) -> str:
    task = payload.get("task") if isinstance(payload.get("task"), dict) else {}
    return str(task.get("bucket") or payload.get("bucket") or "unknown")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Build observable-feature dataset and run MVP early-failure + "
            "task-held-out all-pairs cross-paradigm transfer evaluation."
        )
    )
    parser.add_argument("--runs-dir", default="runs")
    parser.add_argument("--dataset-out", default="runs/phase2_features.jsonl")
    parser.add_argument("--out", default="reports/phase2_results.json")
    parser.add_argument("--n-splits", type=int, default=5)
    parser.add_argument("--epochs", type=int, default=150)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="Filter payloads by config.temperature (repeat protocol); also used for meta.",
    )
    parser.add_argument(
        "--all-repeats",
        action="store_true",
        help="Include all repeats per (task, paradigm), taking latest per repeat; default: legacy latest per task/paradigm.",
    )
    args = parser.parse_args()

    if args.all_repeats:
        payloads_all = load_payloads_with_repeats(
            args.runs_dir,
            temperature=args.temperature if args.temperature is not None else 0.0,
        )
    else:
        payloads_all = load_payloads(args.runs_dir)
        if args.temperature is not None:
            payloads_all = [
                p for p in payloads_all if abs(float((p.get("config") or {}).get("temperature", 0.0) or 0.0) - args.temperature) <= 1e-9
            ]
    payloads = [p for p in payloads_all if p.get("paradigm") in PARADIGMS]
    rows = build_dataset(payloads, checkpoints=ALL_CHECKPOINTS)
    n_rows = write_dataset(rows, args.dataset_out)

    task_ids = sorted({str(p.get("task_id")) for p in payloads})
    paradigm_counts = {}
    bucket_counts: dict[str, dict[str, dict[str, int]]] = {}
    for name in PARADIGMS:
        subset = [p for p in payloads if p.get("paradigm") == name]
        n_fail = sum(1 for p in subset if not (p.get("result") or {}).get("success"))
        paradigm_counts[name] = {"n": len(subset), "n_failure": n_fail}
        by_bucket: dict[str, dict[str, int]] = {}
        for payload in subset:
            bucket = _bucket_of(payload)
            info = by_bucket.setdefault(bucket, {"n": 0, "n_failure": 0})
            info["n"] += 1
            info["n_failure"] += 0 if (payload.get("result") or {}).get("success") else 1
        bucket_counts[name] = by_bucket
    fail_notes = "; ".join(
        f"{name} failures={info['n_failure']}/{info['n']}" for name, info in paradigm_counts.items()
    )
    repeats_seen = sorted({int(p.get("repeat", 0) or 0) for p in payloads})
    n_unique_tasks = len(task_ids)
    n_runs_desc = (
        f"{n_unique_tasks} tasks x 3 paradigms x {len(repeats_seen)} repeats "
        f"(payloads={len(payloads)})"
        if len(repeats_seen) > 1
        else f"{n_unique_tasks} tasks x 3 paradigms x 1 run (payloads={len(payloads)})"
    )
    temp_meta = args.temperature if args.temperature is not None else "mixed/legacy"
    limitations = [
        f"Sample: {n_runs_desc}; high variance.",
        "Online checkpoints k1/k2/k3/k4/k6 use only the first k steps and skip runs that ended before k; "
        "first/p25/p50/p75/last use final trajectory length and are retrospective diagnostics only.",
        "Cross-paradigm transfer is task-held-out: target task groups are held out from source training; "
        "repeats of the same task stay in the same group.",
        "Primary model features exclude outcome-adjacent features "
        f"{list(OUTCOME_ADJACENT_FEATURES)}; single-feature AUROC and rule baseline are still reported.",
        f"Failure counts: {fail_notes}; if a paradigm has very few failures, its AUROC/AUPRC is unstable or trivial.",
        "Strict exact grading counts trailing-zero format differences as failures; see sensitivity note.",
        f"temperature={temp_meta}; at temperature=0 repeats are deterministic and not independent samples; "
        "temperature>0 repeats are a separate protocol and are never mixed with temperature=0 baseline.",
        "DeepSeek-chat only; fixed Chinese task set; not generalizable to other models or frameworks.",
    ]

    results: dict = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "runs_dir": str(args.runs_dir),
            "n_payloads": len(payloads),
            "n_rows": n_rows,
            "n_tasks": len(task_ids),
            "n_repeats": len(repeats_seen),
            "repeats_seen": repeats_seen,
            "temperature": temp_meta,
            "all_repeats": bool(args.all_repeats),
            "paradigm_counts": paradigm_counts,
            "bucket_counts": bucket_counts,
            "checkpoints": list(ALL_CHECKPOINTS),
            "online_checkpoints": list(ONLINE_CHECKPOINTS),
            "offline_checkpoints": list(CHECKPOINTS),
            "feature_names": list(PRIMARY_FEATURE_NAMES),
            "all_feature_names": list(FEATURE_NAMES),
            "excluded_outcome_adjacent_features": list(OUTCOME_ADJACENT_FEATURES),
            "label": "1 = final failure (not result.success), 0 = success",
            "protocol": (
                "See docs/PHASE2_PLAN.md. Online fixed-step checkpoints k1,k2,k3,k4,k6; "
                "offline progress checkpoints for retrospective comparison; grouped 5-fold CV by task_id "
                "within paradigm; task-held-out GroupKFold transfer across paradigm; "
                "only observable trace-prefix features; exploratory, no originality claim."
            ),
            "n_splits": args.n_splits,
            "seed": args.seed,
            "epochs": args.epochs,
            "limitations": limitations,
        },
        "within_paradigm": {},
        "cross_paradigm": {},
        "by_bucket": {},
    }

    for paradigm in PARADIGMS:
        results["within_paradigm"][paradigm] = {}
        for checkpoint in ALL_CHECKPOINTS:
            results["within_paradigm"][paradigm][checkpoint] = evaluate_within_paradigm(
                rows,
                paradigm,
                checkpoint,
                n_splits=args.n_splits,
                seed=args.seed,
                epochs=args.epochs,
                feature_names=PRIMARY_FEATURE_NAMES,
            )

    for checkpoint in ALL_CHECKPOINTS:
        results["cross_paradigm"][checkpoint] = {}
        for source in PARADIGMS:
            results["cross_paradigm"][checkpoint][source] = {}
            for target in PARADIGMS:
                if source == target:
                    continue
                results["cross_paradigm"][checkpoint][source][target] = {}
                for model_name in ("majority", "logistic", "mlp"):
                    results["cross_paradigm"][checkpoint][source][target][model_name] = evaluate_transfer(
                        rows,
                        source,
                        target,
                        checkpoint,
                        model_name=model_name,
                        seed=args.seed,
                        epochs=args.epochs,
                        n_splits=args.n_splits,
                        feature_names=PRIMARY_FEATURE_NAMES,
                    )

    bucket_names = sorted({str(row.get("bucket", "unknown")) for row in rows})
    for bucket in bucket_names:
        results["by_bucket"][bucket] = {}
        for paradigm in PARADIGMS:
            results["by_bucket"][bucket][paradigm] = {}
            for checkpoint in ("k1", "k6", "last"):
                results["by_bucket"][bucket][paradigm][checkpoint] = evaluate_within_paradigm(
                    rows,
                    paradigm,
                    checkpoint,
                    n_splits=args.n_splits,
                    seed=args.seed,
                    epochs=args.epochs,
                    feature_names=PRIMARY_FEATURE_NAMES,
                    bucket=bucket,
                )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"MVP core dataset: {len(payloads)} payloads -> {n_rows} rows -> {args.dataset_out}")
    print("Bucket failure counts:")
    for name in PARADIGMS:
        print(f"  {name}: {bucket_counts[name]}")
    print("Within-paradigm online checkpoints (grouped CV):")
    for paradigm in PARADIGMS:
        for checkpoint in ONLINE_CHECKPOINTS:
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
    print("Cross-paradigm online checkpoints (task-held-out all source -> target):")
    for checkpoint in ONLINE_CHECKPOINTS:
        for source in PARADIGMS:
            for target in PARADIGMS:
                if source == target:
                    continue
                for name in ("majority", "logistic", "mlp"):
                    res = results["cross_paradigm"][checkpoint][source][target][name]
                    m = res["metrics"]
                    print(
                        f"  {checkpoint:5} {source}->{target:5} {name:8} "
                        f"n_pos_src={res.get('n_positive_source')} n_pos_tgt={res.get('n_positive_target')} "
                        f"AUROC {_fmt(m['auroc'])} AUPRC {_fmt(m['auprc'])} "
                        f"recall@10%FPR {_fmt(m['recall_at_10fpr'])} status={res.get('status')} "
                        f"heldout={res.get('task_held_out')}"
                    )
    print(f"Offline retrospective checkpoints and by-bucket results are in {out_path}")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
