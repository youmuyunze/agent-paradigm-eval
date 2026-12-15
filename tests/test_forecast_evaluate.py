from forecast.evaluate import evaluate_transfer
from forecast.features import FEATURE_NAMES


def _rows(paradigm: str, labels: list[int], offset: float = 0.0):
    rows = []
    for i, label in enumerate(labels):
        features = {name: 0.0 for name in FEATURE_NAMES}
        features["progress_ratio"] = float(i + 1) / 12.0
        features["tokens_latest"] = float(i + 1) + offset
        features["tokens_cum"] = float(i + 1) + offset
        features["has_answer"] = float(i % 2)
        rows.append(
            {
                "task_id": f"{paradigm}-{i}",
                "paradigm": paradigm,
                "checkpoint": "last",
                "prefix_steps": 1,
                "total_steps": 1,
                "label": label,
                "success": label == 0,
                "failure_label": "success" if label == 0 else "wrong_answer",
                "features": features,
            }
        )
    return rows


def test_evaluate_transfer_reports_source_and_target_positive_counts():
    rows = _rows("cot", [0, 1, 0, 1, 0, 1]) + _rows("react", [0, 1, 0, 1, 0, 1], offset=2.0)
    result = evaluate_transfer(rows, "cot", "react", "last", model_name="logistic")
    assert result["status"] == "ok"
    assert result["source"] == "cot"
    assert result["target"] == "react"
    assert result["n_source"] == 6
    assert result["n_target"] == 6
    assert result["n_positive_source"] == 3
    assert result["n_positive_target"] == 3
    assert result["n_classes_source"] == 2
    assert result["metrics"]["auroc"] is not None
    assert result["metrics"]["auprc"] is not None


def test_evaluate_transfer_flags_single_class_source():
    rows = _rows("cot", [0, 0, 0]) + _rows("react", [0, 1, 0, 1])
    result = evaluate_transfer(rows, "cot", "react", "last", model_name="logistic")
    assert result["status"] == "insufficient_source_classes"
    assert result["n_positive_source"] == 0
    assert result["n_classes_source"] == 1
    assert result["metrics"]["auroc"] is not None


def test_evaluate_transfer_holds_out_target_tasks():
    labels = [0, 1, 0, 1, 0, 1, 0, 1]
    source = _rows("cot", labels, offset=0.0)
    target = _rows("react", labels, offset=2.0)
    for i in range(len(source)):
        source[i]["task_id"] = f"task-{i}"
        target[i]["task_id"] = f"task-{i}"
    result = evaluate_transfer(
        source + target,
        "cot",
        "react",
        "last",
        model_name="logistic",
        n_splits=4,
    )
    assert result["task_held_out"] is True
    assert result["n_splits"] == 4
    assert result["fold_source_sizes"]
    assert all(size < len(source) for size in result["fold_source_sizes"])
