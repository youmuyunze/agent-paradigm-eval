"""Baselines, PyTorch model and evaluation for the MVP core.

All evaluation is exploratory: 48 tasks, 3 paradigms, 1 run per combination.
Protocol: observable prefix features only; online fixed-step checkpoints
(k1/k2/k3/k4/k6) plus offline retrospective checkpoints; grouped CV by task_id;
cross-paradigm transfer is task-held-out (train source on tasks outside the
target test task groups).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURE_NAMES, OUTCOME_ADJACENT_FEATURES, PRIMARY_FEATURE_NAMES

MODEL_NAMES = ("majority", "rule", "logistic", "mlp")


class TorchMLP:
    """Small deterministic MLP with internal feature standardization."""

    def __init__(self, seed: int = 0, epochs: int = 150, lr: float = 0.01, hidden: int = 16):
        self.seed = seed
        self.epochs = epochs
        self.lr = lr
        self.hidden = hidden
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None
        self.model_ = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "TorchMLP":
        import torch
        import torch.nn as nn

        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.float32)
        torch.manual_seed(self.seed)
        np.random.seed(self.seed)
        torch.use_deterministic_algorithms(False)
        self.mean_ = X.mean(axis=0)
        self.std_ = X.std(axis=0)
        self.std_[self.std_ < 1e-8] = 1.0
        Xs = (X - self.mean_) / self.std_
        hidden = int(self.hidden)
        self.model_ = nn.Sequential(
            nn.Linear(X.shape[1], hidden),
            nn.ReLU(),
            nn.Linear(hidden, max(4, hidden // 2)),
            nn.ReLU(),
            nn.Linear(max(4, hidden // 2), 1),
        )
        optimizer = torch.optim.Adam(self.model_.parameters(), lr=self.lr)
        loss_fn = nn.BCEWithLogitsLoss()
        xb = torch.from_numpy(Xs)
        yb = torch.from_numpy(y)
        self.model_.train()
        for _ in range(int(self.epochs)):
            optimizer.zero_grad()
            logits = self.model_(xb).squeeze(-1)
            loss = loss_fn(logits, yb)
            loss.backward()
            optimizer.step()
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        import torch

        if self.model_ is None or self.mean_ is None or self.std_ is None:
            raise RuntimeError("TorchMLP must be fitted first")
        X = np.asarray(X, dtype=np.float32)
        Xs = (X - self.mean_) / self.std_
        self.model_.eval()
        with torch.no_grad():
            logits = self.model_(torch.from_numpy(Xs)).squeeze(-1)
            probs = torch.sigmoid(logits).cpu().numpy()
        return np.clip(probs, 1e-6, 1.0 - 1e-6)


def _rows_xy(
    rows: list[dict[str, Any]],
    feature_names: tuple[str, ...] = PRIMARY_FEATURE_NAMES,
) -> tuple[np.ndarray, np.ndarray]:
    names = tuple(feature_names)
    if not rows:
        return np.zeros((0, len(names)), dtype=float), np.zeros((0,), dtype=int)
    X = np.array(
        [[float(row["features"][name]) for name in names] for row in rows],
        dtype=float,
    )
    y = np.array([int(row["label"]) for row in rows], dtype=int)
    return X, y


def _positive_proba(model: Any, X: np.ndarray) -> np.ndarray:
    proba = np.asarray(model.predict_proba(X), dtype=float)
    if proba.ndim == 2:
        return proba[:, 1].reshape(-1)
    return proba.reshape(-1)


def _make_model(model_name: str, seed: int = 0, epochs: int = 150) -> Any:
    if model_name == "logistic":
        return make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=1000, random_state=seed),
        )
    if model_name == "mlp":
        return TorchMLP(seed=seed, epochs=epochs)
    raise ValueError(f"unsupported model: {model_name}")


def _fit_predict_fold(
    model_name: str,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    seed: int,
    epochs: int,
) -> tuple[np.ndarray, bool]:
    """Fit on fold training rows; return predictions and whether both classes existed."""
    base_rate = float(y_train.mean()) if len(y_train) else 0.5
    if model_name == "majority":
        return np.full(len(X_test), base_rate, dtype=float), True
    if len(np.unique(y_train)) < 2:
        return np.full(len(X_test), base_rate, dtype=float), False
    model = _make_model(model_name, seed=seed, epochs=epochs)
    model.fit(X_train, y_train)
    return _positive_proba(model, X_test), True


def _recall_at_fpr(y_true: np.ndarray, y_score: np.ndarray, max_fpr: float = 0.10) -> float:
    fpr, tpr, _ = roc_curve(y_true, y_score, drop_intermediate=False)
    mask = fpr <= max_fpr + 1e-12
    if not mask.any():
        return 0.0
    return float(tpr[mask].max())


def compute_metrics(y_true: Any, y_score: Any) -> dict[str, Any]:
    y_true = np.asarray(y_true, dtype=int)
    y_score = np.asarray(y_score, dtype=float)
    n = int(len(y_true))
    n_positive = int(y_true.sum()) if n else 0
    n_negative = n - n_positive
    result: dict[str, Any] = {
        "n": n,
        "n_positive": n_positive,
        "n_negative": n_negative,
        "prevalence": (n_positive / n) if n else 0.0,
        "status": "ok",
        "auroc": None,
        "auprc": None,
        "auprc_lift": None,
        "recall_at_10fpr": None,
        "brier": None,
    }
    if n == 0 or n_positive == 0 or n_negative == 0:
        result["status"] = "insufficient_classes"
        return result
    result["auroc"] = float(roc_auc_score(y_true, y_score))
    result["auprc"] = float(average_precision_score(y_true, y_score))
    result["auprc_lift"] = float(result["auprc"] - result["prevalence"])
    result["recall_at_10fpr"] = _recall_at_fpr(y_true, y_score, 0.10)
    if float(np.min(y_score)) >= 0.0 and float(np.max(y_score)) <= 1.0:
        result["brier"] = float(brier_score_loss(y_true, y_score))
    else:
        result["brier"] = None
    return result


def rule_score(row: dict[str, Any]) -> float:
    f = row["features"]
    return float(
        2.0 * f["plan_parse_failed"]
        + f["format_hint_count"]
        + f["error_obs_rate"]
        + 0.5 * f["repeat_action_rate"]
        + (0.0 if f["has_answer"] else 0.5)
    )


def evaluate_rule(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"status": "no_rows", "model": "rule", "metrics": compute_metrics([], [])}
    y = np.array([int(row["label"]) for row in rows], dtype=int)
    scores = np.array([rule_score(row) for row in rows], dtype=float)
    return {"status": "ok", "model": "rule", "metrics": compute_metrics(y, scores)}


def grouped_cv(
    rows: list[dict[str, Any]],
    model_name: str,
    n_splits: int = 5,
    seed: int = 0,
    epochs: int = 150,
    feature_names: tuple[str, ...] = PRIMARY_FEATURE_NAMES,
    return_predictions: bool = False,
) -> dict[str, Any]:
    if not rows:
        return {"status": "no_rows", "model": model_name, "metrics": compute_metrics([], [])}
    X, y = _rows_xy(rows, feature_names)
    groups = np.array([str(row["task_id"]) for row in rows])
    n_groups = len(set(groups.tolist()))
    if n_groups < 2:
        return {
            "status": "too_few_groups",
            "model": model_name,
            "metrics": compute_metrics(y, np.full(len(rows), 0.5)),
        }
    k = max(2, min(int(n_splits), n_groups))
    oof = np.full(len(rows), 0.5, dtype=float)
    fold_warnings: list[str] = []
    splitter = GroupKFold(n_splits=k, shuffle=True, random_state=seed)
    for fold_index, (train_idx, test_idx) in enumerate(splitter.split(X, y, groups)):
        pred, ok = _fit_predict_fold(
            model_name,
            X[train_idx],
            y[train_idx],
            X[test_idx],
            seed=seed,
            epochs=epochs,
        )
        if not ok:
            fold_warnings.append(f"fold {fold_index}: source/train has a single class")
        oof[test_idx] = pred
    metrics = compute_metrics(y, oof)
    status = "ok" if metrics["status"] == "ok" else "insufficient_target_classes"
    if fold_warnings:
        status = "partial_fold_classes"
    out = {
        "status": status,
        "model": model_name,
        "n_folds": k,
        "fold_warnings": fold_warnings,
        "feature_names": list(feature_names),
        "excluded_features": list(OUTCOME_ADJACENT_FEATURES),
        "metrics": metrics,
    }
    if return_predictions:
        out["predictions"] = oof.tolist()
        out["y_true"] = y.tolist()
        out["task_ids"] = groups.tolist()
    return out


def single_feature_auroc(rows: list[dict[str, Any]]) -> dict[str, float | None] | None:
    if not rows:
        return None
    y = np.array([int(row["label"]) for row in rows], dtype=int)
    if len(set(y.tolist())) < 2:
        return {name: None for name in FEATURE_NAMES}
    out: dict[str, float | None] = {}
    for name in FEATURE_NAMES:
        scores = np.array([float(row["features"][name]) for row in rows], dtype=float)
        try:
            out[name] = float(roc_auc_score(y, scores))
        except ValueError:
            out[name] = None
    return out


def evaluate_within_paradigm(
    rows: list[dict[str, Any]],
    paradigm: str,
    checkpoint: str,
    n_splits: int = 5,
    seed: int = 0,
    epochs: int = 150,
    feature_names: tuple[str, ...] = PRIMARY_FEATURE_NAMES,
    bucket: str | None = None,
) -> dict[str, Any]:
    subset = [
        row
        for row in rows
        if row["paradigm"] == paradigm
        and row["checkpoint"] == checkpoint
        and (bucket is None or row.get("bucket") == bucket)
    ]
    model_results: dict[str, Any] = {}
    for model_name in MODEL_NAMES:
        if model_name == "rule":
            model_results[model_name] = evaluate_rule(subset)
        else:
            model_results[model_name] = grouped_cv(
                subset,
                model_name,
                n_splits=n_splits,
                seed=seed,
                epochs=epochs,
                feature_names=feature_names,
            )
    return {
        "paradigm": paradigm,
        "checkpoint": checkpoint,
        "bucket": bucket,
        "n": len(subset),
        "n_positive": int(sum(int(row["label"]) for row in subset)),
        "feature_names": list(feature_names),
        "excluded_features": list(OUTCOME_ADJACENT_FEATURES),
        "models": model_results,
        "single_feature_auroc": single_feature_auroc(subset),
    }


def evaluate_transfer(
    rows: list[dict[str, Any]],
    source_paradigm: str,
    target_paradigm: str,
    checkpoint: str,
    model_name: str = "logistic",
    seed: int = 0,
    epochs: int = 150,
    n_splits: int = 5,
    feature_names: tuple[str, ...] = PRIMARY_FEATURE_NAMES,
    bucket: str | None = None,
    return_predictions: bool = False,
) -> dict[str, Any]:
    """Task-held-out cross-paradigm transfer evaluation.

    For each target fold, source rows whose task_id is in the held-out target
    task set are excluded from training; only target rows in that task group
    are predicted. This prevents the evaluator from measuring task-identity
    memorization instead of paradigm transfer.
    """
    source = [
        row
        for row in rows
        if row["paradigm"] == source_paradigm
        and row["checkpoint"] == checkpoint
        and (bucket is None or row.get("bucket") == bucket)
    ]
    target = [
        row
        for row in rows
        if row["paradigm"] == target_paradigm
        and row["checkpoint"] == checkpoint
        and (bucket is None or row.get("bucket") == bucket)
    ]
    if not source or not target:
        return {
            "status": "no_rows",
            "source": source_paradigm,
            "target": target_paradigm,
            "checkpoint": checkpoint,
            "bucket": bucket,
            "model": model_name,
            "task_held_out": True,
            "n_source": len(source),
            "n_target": len(target),
            "metrics": compute_metrics([], []),
        }
    Xs, ys = _rows_xy(source, feature_names)
    Xt, yt = _rows_xy(target, feature_names)
    source_rate = float(ys.mean()) if len(ys) else 0.5
    source_classes = int(len(np.unique(ys)))
    target_groups = [str(row["task_id"]) for row in target]
    n_target_groups = len(set(target_groups))
    base_fields: dict[str, Any] = {
        "source": source_paradigm,
        "target": target_paradigm,
        "checkpoint": checkpoint,
        "bucket": bucket,
        "model": model_name,
        "task_held_out": True,
        "n_source": len(source),
        "n_target": len(target),
        "n_positive_source": int(ys.sum()),
        "n_classes_source": source_classes,
        "n_positive_target": int(yt.sum()),
        "feature_names": list(feature_names),
        "excluded_features": list(OUTCOME_ADJACENT_FEATURES),
    }

    if model_name == "majority":
        if n_target_groups < 2:
            pred = np.full(len(target), source_rate, dtype=float)
            return {
                **base_fields,
                "status": "too_few_target_groups",
                "n_splits": 0,
                "fold_source_sizes": [],
                "fold_target_sizes": [],
                "fold_warnings": [],
                "metrics": compute_metrics(yt, pred),
            }
    elif source_classes < 2:
        pred = np.full(len(target), source_rate, dtype=float)
        return {
            **base_fields,
            "status": "insufficient_source_classes",
            "n_splits": 0,
            "fold_source_sizes": [],
            "fold_target_sizes": [],
            "fold_warnings": [],
            "metrics": compute_metrics(yt, pred),
        }
    elif n_target_groups < 2:
        return {
            **base_fields,
            "status": "too_few_target_groups",
            "n_splits": 0,
            "fold_source_sizes": [],
            "fold_target_sizes": [],
            "fold_warnings": [],
            "metrics": compute_metrics(yt, np.full(len(target), 0.5, dtype=float)),
        }

    k = max(2, min(int(n_splits), n_target_groups))
    splitter = GroupKFold(n_splits=k, shuffle=True, random_state=seed)
    dummy_X = np.zeros(len(target), dtype=float)
    groups = np.array(target_groups)
    oof = np.full(len(target), source_rate, dtype=float)
    fold_warnings: list[str] = []
    fold_source_sizes: list[int] = []
    fold_target_sizes: list[int] = []
    for fold_index, (_, test_idx) in enumerate(splitter.split(dummy_X, yt, groups)):
        test_task_ids = {str(target[i]["task_id"]) for i in test_idx}
        train_source = [row for row in source if str(row["task_id"]) not in test_task_ids]
        fold_source_sizes.append(len(train_source))
        fold_target_sizes.append(len(test_idx))
        if not train_source:
            fold_warnings.append(f"fold {fold_index}: no source rows after task holdout")
            oof[test_idx] = source_rate
            continue
        Xtr, ytr = _rows_xy(train_source, feature_names)
        pred, ok = _fit_predict_fold(
            model_name,
            Xtr,
            ytr,
            Xt[test_idx],
            seed=seed,
            epochs=epochs,
        )
        if not ok:
            fold_warnings.append(f"fold {fold_index}: source/train has a single class after task holdout")
        oof[test_idx] = pred
    metrics = compute_metrics(yt, oof)
    status = "ok" if metrics["status"] == "ok" else "insufficient_target_classes"
    if fold_warnings:
        status = "partial_fold_classes"
    out = {
        **base_fields,
        "status": status,
        "n_splits": k,
        "fold_source_sizes": fold_source_sizes,
        "fold_target_sizes": fold_target_sizes,
        "fold_warnings": fold_warnings,
        "metrics": metrics,
    }
    if return_predictions:
        out["predictions"] = oof.tolist()
        out["y_true"] = yt.tolist()
        out["target_task_ids"] = target_groups
    return out


def evaluate_transfer_calibrated(
    rows: list[dict[str, Any]],
    source_paradigm: str,
    target_paradigm: str,
    checkpoint: str,
    model_name: str = "logistic",
    seed: int = 0,
    epochs: int = 150,
    n_splits: int = 5,
    feature_names: tuple[str, ...] = PRIMARY_FEATURE_NAMES,
    bucket: str | None = None,
    return_predictions: bool = False,
) -> dict[str, Any]:
    """Task-held-out cross-paradigm transfer with target-side Platt calibration.

    For each target fold, source model is trained on source tasks outside the
    held-out target task ids, then calibrated on target rows whose task_ids are
    also outside the test fold; the calibrated model predicts the held-out
    target task groups. Test tasks never enter training or calibration.
    """
    source = [
        row
        for row in rows
        if row["paradigm"] == source_paradigm
        and row["checkpoint"] == checkpoint
        and (bucket is None or row.get("bucket") == bucket)
    ]
    target = [
        row
        for row in rows
        if row["paradigm"] == target_paradigm
        and row["checkpoint"] == checkpoint
        and (bucket is None or row.get("bucket") == bucket)
    ]
    base_fields: dict[str, Any] = {
        "source": source_paradigm,
        "target": target_paradigm,
        "checkpoint": checkpoint,
        "bucket": bucket,
        "model": model_name,
        "task_held_out": True,
        "calibration": "platt_target_training_tasks",
        "n_source": len(source),
        "n_target": len(target),
        "feature_names": list(feature_names),
        "excluded_features": list(OUTCOME_ADJACENT_FEATURES),
    }
    if not source or not target:
        return {
            **base_fields,
            "status": "no_rows",
            "n_positive_source": int(sum(int(r["label"]) for r in source)),
            "n_positive_target": int(sum(int(r["label"]) for r in target)),
            "n_classes_source": 0,
            "metrics": compute_metrics([], []),
        }
    if model_name not in {"logistic", "mlp"}:
        raise ValueError("calibrated transfer supports logistic/mlp only")
    Xs, ys = _rows_xy(source, feature_names)
    Xt, yt = _rows_xy(target, feature_names)
    source_classes = int(len(np.unique(ys)))
    target_groups = [str(row["task_id"]) for row in target]
    n_target_groups = len(set(target_groups))
    base_fields.update(
        {
            "n_positive_source": int(ys.sum()),
            "n_classes_source": source_classes,
            "n_positive_target": int(yt.sum()),
        }
    )
    if source_classes < 2 or n_target_groups < 2:
        return {
            **base_fields,
            "status": "insufficient_source_classes_or_target_groups",
            "n_splits": 0,
            "fold_source_sizes": [],
            "fold_target_sizes": [],
            "fold_warnings": [],
            "calibration_target_counts": [],
            "metrics": compute_metrics(yt, np.full(len(target), 0.5, dtype=float)),
        }
    k = max(2, min(int(n_splits), n_target_groups))
    splitter = GroupKFold(n_splits=k, shuffle=True, random_state=seed)
    dummy_X = np.zeros(len(target), dtype=float)
    groups = np.array(target_groups)
    oof = np.full(len(target), float(ys.mean()), dtype=float)
    fold_warnings: list[str] = []
    fold_source_sizes: list[int] = []
    fold_target_sizes: list[int] = []
    calibration_counts: list[int] = []
    for fold_index, (_, test_idx) in enumerate(splitter.split(dummy_X, yt, groups)):
        test_task_ids = {str(target[i]["task_id"]) for i in test_idx}
        train_source = [row for row in source if str(row["task_id"]) not in test_task_ids]
        train_target = [row for row in target if str(row["task_id"]) not in test_task_ids]
        fold_source_sizes.append(len(train_source))
        fold_target_sizes.append(len(test_idx))
        calibration_counts.append(len(train_target))
        if not train_source or not train_target:
            fold_warnings.append(f"fold {fold_index}: empty source/target training rows after task holdout")
            continue
        Xtr_s, ytr_s = _rows_xy(train_source, feature_names)
        Xtr_t, ytr_t = _rows_xy(train_target, feature_names)
        if len(np.unique(ytr_s)) < 2:
            fold_warnings.append(f"fold {fold_index}: source training has a single class")
            continue
        model = _make_model(model_name, seed=seed, epochs=epochs)
        model.fit(Xtr_s, ytr_s)
        cal_scores = _positive_proba(model, Xtr_t)
        if len(np.unique(ytr_t)) < 2:
            fold_warnings.append(f"fold {fold_index}: target calibration set has a single class; using uncalibrated scores")
            oof[test_idx] = _positive_proba(model, Xt[test_idx])
            continue
        calibrator = LogisticRegression(max_iter=1000, random_state=seed)
        calibrator.fit(cal_scores.reshape(-1, 1), ytr_t)
        test_scores = _positive_proba(model, Xt[test_idx])
        oof[test_idx] = np.clip(
            calibrator.predict_proba(test_scores.reshape(-1, 1))[:, 1],
            1e-6,
            1.0 - 1e-6,
        )
    metrics = compute_metrics(yt, oof)
    status = "ok" if metrics["status"] == "ok" else "insufficient_target_classes"
    if fold_warnings:
        status = "partial_fold_classes"
    out = {
        **base_fields,
        "status": status,
        "n_splits": k,
        "fold_source_sizes": fold_source_sizes,
        "fold_target_sizes": fold_target_sizes,
        "fold_warnings": fold_warnings,
        "calibration_target_counts": calibration_counts,
        "calibration_target_rows_total": int(sum(calibration_counts)),
        "metrics": metrics,
    }
    if return_predictions:
        out["predictions"] = oof.tolist()
        out["y_true"] = yt.tolist()
        out["target_task_ids"] = target_groups
    return out
