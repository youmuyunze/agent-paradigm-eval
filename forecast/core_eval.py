"""Statistics and core-innovation evaluation wrappers.

All evaluations are exploratory. Bootstrap resamples task groups (task_id) so
repeats of the same task stay together; reported p-values are one-sided
bootstrap tail probabilities for AUPRC lift > 0 and are Holm-adjusted in the
CLI across the tested transfer cells.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import roc_auc_score, roc_curve

from .evaluate import (
    compute_metrics,
    evaluate_rule,
    evaluate_transfer,
    evaluate_transfer_calibrated,
    grouped_cv,
)


def single_feature_auroc_custom(
    rows: list[dict[str, Any]],
    feature_names: tuple[str, ...],
) -> dict[str, float | None] | None:
    if not rows:
        return None
    y = np.array([int(row["label"]) for row in rows], dtype=int)
    if len(set(y.tolist())) < 2:
        return {name: None for name in feature_names}
    out: dict[str, float | None] = {}
    for name in feature_names:
        scores = np.array([float(row["features"][name]) for row in rows], dtype=float)
        try:
            out[name] = float(roc_auc_score(y, scores))
        except ValueError:
            out[name] = None
    return out


def bootstrap_metrics(
    y_true: Any,
    y_score: Any,
    groups: Any,
    n_boot: int = 200,
    seed: int = 0,
) -> dict[str, Any]:
    """Task-group bootstrap 95% CI for AUROC/AUPRC/AUPRC-lift/recall@10%FPR."""
    y = np.asarray(y_true, dtype=int)
    scores = np.asarray(y_score, dtype=float)
    groups = np.asarray(groups)
    keys = ("auroc", "auprc", "auprc_lift", "recall_at_10fpr")
    if len(y) == 0 or len(set(y.tolist())) < 2:
        return {k: None for k in keys} | {"n_boot_ok": 0, "p_auprc_lift": None}
    unique = sorted(set(groups.tolist()))
    if len(unique) < 2:
        return {k: None for k in keys} | {"n_boot_ok": 0, "p_auprc_lift": None}
    idx_by_group = {g: np.where(groups == g)[0] for g in unique}
    rng = np.random.default_rng(seed)
    values: dict[str, list[float]] = {k: [] for k in keys}
    p_ok = 0
    p_lift_le0 = 0
    for _ in range(int(n_boot)):
        sampled = rng.choice(np.array(unique, dtype=object), size=len(unique), replace=True)
        idx = np.concatenate([idx_by_group[g] for g in sampled])
        metrics = compute_metrics(y[idx], scores[idx])
        if metrics.get("status") != "ok":
            continue
        p_ok += 1
        for key in keys:
            values[key].append(float(metrics[key]))
        if metrics.get("auprc_lift") is not None and metrics["auprc_lift"] <= 0.0:
            p_lift_le0 += 1
    out: dict[str, Any] = {}
    for key, vals in values.items():
        if len(vals) >= 20:
            out[key] = [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]
        else:
            out[key] = None
    out["n_boot_ok"] = p_ok
    out["p_auprc_lift"] = float((1 + p_lift_le0) / (p_ok + 1)) if p_ok else None
    return out


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni step-down adjusted p-values."""
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted: dict[str, float] = {}
    running = 0.0
    for rank, (key, p) in enumerate(items):
        val = min(1.0, (m - rank) * float(p))
        running = max(running, val)
        adjusted[key] = float(running)
    return adjusted


def decision_diagnostics(
    rows: list[dict[str, Any]],
    y_true: Any,
    y_score: Any,
    max_fpr: float = 0.10,
) -> dict[str, Any]:
    """Exploratory fixed-FPR decision diagnostic on OOF scores."""
    y = np.asarray(y_true, dtype=int)
    scores = np.asarray(y_score, dtype=float)
    if len(y) == 0 or len(set(y.tolist())) < 2:
        return {"status": "insufficient_classes"}
    fpr, tpr, thresholds = roc_curve(y, scores, drop_intermediate=False)
    mask = fpr <= max_fpr + 1e-12
    if not mask.any():
        return {"status": "no_valid_threshold"}
    valid_indices = np.where(mask)[0]
    best_idx = int(valid_indices[int(np.argmax(tpr[mask]))])
    threshold = float(thresholds[best_idx])
    pred = (scores >= threshold).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    lead = [
        int(rows[i].get("total_steps", 0)) - int(rows[i].get("prefix_steps", 0))
        for i in range(min(len(rows), len(y)))
        if pred[i] == 1 and y[i] == 1
    ]
    return {
        "status": "ok",
        "threshold": threshold,
        "max_fpr": max_fpr,
        "fpr": fp / (fp + tn) if (fp + tn) else 0.0,
        "recall": recall,
        "precision": precision,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "mean_lead_steps_failures": float(np.mean(lead)) if lead else None,
        "note": "Exploratory OOF threshold oracle diagnostic; not a deployed policy.",
    }


def evaluate_within_core(
    rows: list[dict[str, Any]],
    paradigm: str,
    checkpoint: str,
    feature_names: tuple[str, ...],
    *,
    n_splits: int = 5,
    seed: int = 0,
    epochs: int = 150,
    n_boot: int = 200,
) -> dict[str, Any]:
    subset = [
        row
        for row in rows
        if row["paradigm"] == paradigm and row["checkpoint"] == checkpoint
    ]
    out: dict[str, Any] = {
        "paradigm": paradigm,
        "checkpoint": checkpoint,
        "n": len(subset),
        "n_positive": int(sum(int(row["label"]) for row in subset)),
        "feature_names": list(feature_names),
        "models": {},
        "single_feature_auroc": single_feature_auroc_custom(subset, feature_names),
    }
    for model_name in ("majority", "rule", "logistic", "mlp"):
        if model_name == "rule":
            res = evaluate_rule(subset)
        else:
            res = grouped_cv(
                subset,
                model_name,
                n_splits=n_splits,
                seed=seed,
                epochs=epochs,
                feature_names=feature_names,
                return_predictions=True,
            )
            preds = res.pop("predictions", None)
            y = res.pop("y_true", None)
            groups = res.pop("task_ids", None)
            if preds is not None and y is not None and groups is not None:
                res["bootstrap"] = bootstrap_metrics(y, preds, groups, n_boot=n_boot, seed=seed)
                if checkpoint == "k1":
                    res["decision_diagnostics"] = decision_diagnostics(subset, y, preds)
        out["models"][model_name] = res
    return out


def evaluate_transfer_core(
    rows: list[dict[str, Any]],
    source: str,
    target: str,
    checkpoint: str,
    feature_names: tuple[str, ...],
    model_name: str,
    *,
    calibrated: bool = False,
    n_splits: int = 5,
    seed: int = 0,
    epochs: int = 150,
    n_boot: int = 200,
) -> dict[str, Any]:
    if calibrated:
        res = evaluate_transfer_calibrated(
            rows,
            source,
            target,
            checkpoint,
            model_name=model_name,
            seed=seed,
            epochs=epochs,
            n_splits=n_splits,
            feature_names=feature_names,
            return_predictions=True,
        )
    else:
        res = evaluate_transfer(
            rows,
            source,
            target,
            checkpoint,
            model_name=model_name,
            seed=seed,
            epochs=epochs,
            n_splits=n_splits,
            feature_names=feature_names,
            return_predictions=True,
        )
    preds = res.pop("predictions", None)
    y = res.pop("y_true", None)
    groups = res.pop("target_task_ids", None)
    if preds is not None and y is not None and groups is not None:
        res["bootstrap"] = bootstrap_metrics(y, preds, groups, n_boot=n_boot, seed=seed)
        if checkpoint == "k1":
            target_rows = [
                row
                for row in rows
                if row["paradigm"] == target and row["checkpoint"] == checkpoint
            ]
            res["decision_diagnostics"] = decision_diagnostics(target_rows, y, preds)
    return res
