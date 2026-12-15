"""Baselines, PyTorch model and evaluation for Phase 2.

All evaluation is exploratory: 20 tasks, 3 paradigms, 1 run per combination.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURE_NAMES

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


def _rows_xy(rows: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
    if not rows:
        return np.zeros((0, len(FEATURE_NAMES)), dtype=float), np.zeros((0,), dtype=int)
    X = np.array([[float(row["features"][name]) for name in FEATURE_NAMES] for row in rows], dtype=float)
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
        "status": "ok",
        "auroc": None,
        "auprc": None,
        "recall_at_10fpr": None,
        "brier": None,
    }
    if n == 0 or n_positive == 0 or n_negative == 0:
        result["status"] = "insufficient_classes"
        return result
    result["auroc"] = float(roc_auc_score(y_true, y_score))
    result["auprc"] = float(average_precision_score(y_true, y_score))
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
) -> dict[str, Any]:
    if not rows:
        return {"status": "no_rows", "model": model_name, "metrics": compute_metrics([], [])}
    X, y = _rows_xy(rows)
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
    splitter = GroupKFold(n_splits=k, shuffle=True, random_state=seed)
    for train_idx, test_idx in splitter.split(X, y, groups):
        y_train = y[train_idx]
        base_rate = float(y_train.mean()) if len(y_train) else 0.5
        if model_name == "majority":
            pred = np.full(len(test_idx), base_rate, dtype=float)
        else:
            if len(np.unique(y_train)) < 2:
                pred = np.full(len(test_idx), base_rate, dtype=float)
            else:
                model = _make_model(model_name, seed=seed, epochs=epochs)
                model.fit(X[train_idx], y_train)
                pred = _positive_proba(model, X[test_idx])
        oof[test_idx] = pred
    return {
        "status": "ok",
        "model": model_name,
        "n_folds": k,
        "metrics": compute_metrics(y, oof),
    }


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
) -> dict[str, Any]:
    subset = [
        row
        for row in rows
        if row["paradigm"] == paradigm and row["checkpoint"] == checkpoint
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
            )
    return {
        "paradigm": paradigm,
        "checkpoint": checkpoint,
        "n": len(subset),
        "n_positive": int(sum(int(row["label"]) for row in subset)),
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
) -> dict[str, Any]:
    source = [
        row
        for row in rows
        if row["paradigm"] == source_paradigm and row["checkpoint"] == checkpoint
    ]
    target = [
        row
        for row in rows
        if row["paradigm"] == target_paradigm and row["checkpoint"] == checkpoint
    ]
    if not source or not target:
        return {
            "status": "no_rows",
            "source": source_paradigm,
            "target": target_paradigm,
            "checkpoint": checkpoint,
            "model": model_name,
            "metrics": compute_metrics([], []),
        }
    Xs, ys = _rows_xy(source)
    Xt, yt = _rows_xy(target)
    source_rate = float(ys.mean()) if len(ys) else 0.5
    source_classes = int(len(np.unique(ys)))
    if model_name == "majority":
        pred = np.full(len(target), source_rate, dtype=float)
        status = "ok" if compute_metrics(yt, pred)["status"] == "ok" else "insufficient_target_classes"
    elif source_classes < 2:
        pred = np.full(len(target), source_rate, dtype=float)
        status = "insufficient_source_classes"
    else:
        model = _make_model(model_name, seed=seed, epochs=epochs)
        model.fit(Xs, ys)
        pred = _positive_proba(model, Xt)
        status = "ok" if compute_metrics(yt, pred)["status"] == "ok" else "insufficient_target_classes"
    metrics = compute_metrics(yt, pred)
    return {
        "status": status,
        "source": source_paradigm,
        "target": target_paradigm,
        "checkpoint": checkpoint,
        "model": model_name,
        "n_source": len(source),
        "n_target": len(target),
        "n_positive_source": int(ys.sum()),
        "n_classes_source": source_classes,
        "n_positive_target": int(yt.sum()),
        "metrics": metrics,
    }
