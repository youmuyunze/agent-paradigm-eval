"""Core-innovation CLI: dual-label observable-prefix early warning + transfer audit.

Runs E1 (within-paradigm), E2 (zero-shot task-held-out six-direction transfer),
E3 (target-side Platt calibration), E4 (feature set F0 vs F1), E5 (k1 decision
diagnostics) and E6 (strict vs normalized labels) on the pre-registered protocol
in docs/CORE_INNOVATION_PROTOCOL.md.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .core_dataset import build_core_dataset
from .core_eval import evaluate_transfer_core, evaluate_within_core, holm_adjust
from .core_labels import label_flip_summary, load_task_map
from .dataset import load_payloads_with_repeats, write_dataset
from .features import (
    ALL_CHECKPOINTS,
    CORE_FEATURE_NAMES,
    EVENT_FEATURE_NAMES,
    ONLINE_CHECKPOINTS,
    PRIMARY_FEATURE_NAMES,
)

PARADIGMS = ("cot", "react", "plan")
FEATURE_SETS = {"F0": PRIMARY_FEATURE_NAMES, "F1": CORE_FEATURE_NAMES}
DEFAULT_TASKS = [
    "tasks/tasks.jsonl",
    "tasks/hard_tasks.jsonl",
    "tasks/extra_tasks.jsonl",
    "tasks/extra2_tasks.jsonl",
]


def _fmt(value: float | None) -> str:
    return "NA" if value is None else f"{value:.3f}"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-dir", default="runs")
    parser.add_argument("--tasks", nargs="+", default=DEFAULT_TASKS)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--dataset-out", default="runs/core_innovation_features.jsonl")
    parser.add_argument("--out", default="reports/core_innovation_results.json")
    parser.add_argument("--n-splits", type=int, default=5)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--epochs", type=int, default=150)
    parser.add_argument("--n-boot", type=int, default=200)
    parser.add_argument(
        "--skip-cross",
        action="store_true",
        help="Skip E2/E3 cross-paradigm evaluation (debug only).",
    )
    args = parser.parse_args(argv)

    payloads_all = load_payloads_with_repeats(args.runs_dir, temperature=args.temperature)
    payloads = [p for p in payloads_all if p.get("paradigm") in PARADIGMS]
    tasks = load_task_map(args.tasks)
    rows = build_core_dataset(payloads, tasks, checkpoints=ALL_CHECKPOINTS)
    n_rows = write_dataset(rows, args.dataset_out)
    flips = label_flip_summary(payloads, tasks)

    common = dict(
        n_splits=args.n_splits,
        seed=args.seed,
        epochs=args.epochs,
        n_boot=args.n_boot,
    )
    results: dict = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "protocol": "docs/CORE_INNOVATION_PROTOCOL.md",
            "runs_dir": str(args.runs_dir),
            "temperature": args.temperature,
            "n_payloads": len(payloads),
            "n_rows": n_rows,
            "n_tasks": len(tasks),
            "online_checkpoints": list(ONLINE_CHECKPOINTS),
            "all_checkpoints": list(ALL_CHECKPOINTS),
            "feature_sets": {
                "F0": list(PRIMARY_FEATURE_NAMES),
                "F1": list(CORE_FEATURE_NAMES),
                "event_features": list(EVENT_FEATURE_NAMES),
            },
            "primary_label": "normalized numeric exact (Decimal equality) + pytest runner result",
            "sensitivity_label": "strict exact (label_strict)",
            "label_flips": flips,
            "decision_note": "OOF 10%FPR threshold is an exploratory diagnostic, not a deployed policy.",
            "source_counts_by_paradigm": flips["by_paradigm"],
            "n_splits": args.n_splits,
            "seed": args.seed,
            "epochs": args.epochs,
            "n_boot": args.n_boot,
        },
        "within_paradigm": {},
        "cross_paradigm_zero_shot": {},
        "cross_paradigm_calibrated": {},
    }

    for fset_name, fnames in FEATURE_SETS.items():
        results["within_paradigm"][fset_name] = {}
        for paradigm in PARADIGMS:
            results["within_paradigm"][fset_name][paradigm] = {}
            for checkpoint in ONLINE_CHECKPOINTS:
                results["within_paradigm"][fset_name][paradigm][checkpoint] = evaluate_within_core(
                    rows, paradigm, checkpoint, fnames, **common
                )

    p_refs: list[tuple[str, dict]] = []
    if not args.skip_cross:
        for fset_name, fnames in FEATURE_SETS.items():
            results["cross_paradigm_zero_shot"][fset_name] = {}
            results["cross_paradigm_calibrated"][fset_name] = {}
            for checkpoint in ONLINE_CHECKPOINTS:
                zs_cp: dict = {}
                cal_cp: dict = {}
                for source in PARADIGMS:
                    zs_src: dict = {}
                    cal_src: dict = {}
                    for target in PARADIGMS:
                        if source == target:
                            continue
                        zs_dst: dict = {}
                        cal_dst: dict = {}
                        for model_name in ("majority", "logistic", "mlp"):
                            label = f"zs:{fset_name}:{checkpoint}:{source}>{target}:{model_name}"
                            res = evaluate_transfer_core(
                                rows,
                                source,
                                target,
                                checkpoint,
                                fnames,
                                model_name,
                                calibrated=False,
                                **common,
                            )
                            zs_dst[model_name] = res
                            boot = res.get("bootstrap") or {}
                            if boot.get("p_auprc_lift") is not None:
                                p_refs.append((label, boot))
                        for model_name in ("logistic", "mlp"):
                            label = f"cal:{fset_name}:{checkpoint}:{source}>{target}:{model_name}"
                            res = evaluate_transfer_core(
                                rows,
                                source,
                                target,
                                checkpoint,
                                fnames,
                                model_name,
                                calibrated=True,
                                **common,
                            )
                            cal_dst[model_name] = res
                            boot = res.get("bootstrap") or {}
                            if boot.get("p_auprc_lift") is not None:
                                p_refs.append((label, boot))
                        zs_src[target] = zs_dst
                        cal_src[target] = cal_dst
                    zs_cp[source] = zs_src
                    cal_cp[source] = cal_src
                results["cross_paradigm_zero_shot"][fset_name][checkpoint] = zs_cp
                results["cross_paradigm_calibrated"][fset_name][checkpoint] = cal_cp

        p_values = {key: float(boot["p_auprc_lift"]) for key, boot in p_refs}
        adjusted = holm_adjust(p_values)
        for key, boot in p_refs:
            boot["p_auprc_lift_holm"] = adjusted[key]
        results["meta"]["holm_tests_n"] = len(p_values)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Core dataset: {len(payloads)} payloads -> {n_rows} rows -> {args.dataset_out}")
    print(f"Label flips (strict vs normalized): {flips['n_flipped']}")
    print(f"Label counts by paradigm: {flips['by_paradigm']}")
    print("Within-paradigm k1 (AUPRC lift / recall@10%FPR / AUROC):")
    for fset_name in FEATURE_SETS:
        for paradigm in PARADIGMS:
            cp = results["within_paradigm"][fset_name][paradigm]["k1"]
            parts = []
            for model_name in ("rule", "logistic", "mlp"):
                m = cp["models"][model_name]["metrics"]
                parts.append(
                    f"{model_name}={_fmt(m.get('auprc_lift'))}/{_fmt(m.get('recall_at_10fpr'))}/{_fmt(m.get('auroc'))}"
                )
            print(f"  {fset_name} {paradigm:5} n={cp['n']} pos={cp['n_positive']} | " + " | ".join(parts))
    if not args.skip_cross:
        print("Cross-paradigm k1 zero-shot (target task held-out) logistic/mlp AUPRC lift:")
        for fset_name in FEATURE_SETS:
            for source in PARADIGMS:
                for target in PARADIGMS:
                    if source == target:
                        continue
                    parts = []
                    for model_name in ("logistic", "mlp"):
                        m = results["cross_paradigm_zero_shot"][fset_name]["k1"][source][target][model_name]["metrics"]
                        parts.append(f"{model_name}={_fmt(m.get('auprc_lift'))}")
                    print(f"  {fset_name} {source}->{target}: " + " | ".join(parts))
        print(f"Holm-adjusted transfer tests: {results['meta']['holm_tests_n']}")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
