import numpy as np

from forecast.core_dataset import build_core_dataset
from forecast.core_eval import bootstrap_metrics, decision_diagnostics, holm_adjust
from forecast.core_labels import label_flip_summary, normalized_success
from forecast.features import EVENT_FEATURE_NAMES, extract_event_features


def test_normalized_label_flips_strict_failure_with_equal_numeric():
    task = {"id": "t1", "grader": "exact", "expected": "42.50"}
    payload = {
        "task_id": "t1",
        "paradigm": "plan",
        "timestamp": "2026-01-01",
        "repeat": 1,
        "config": {"max_steps": 12},
        "task": task,
        "result": {
            "success": False,
            "failure_label": "wrong_answer",
            "answer": "42.5",
            "steps": 1,
            "trace": [
                {"type": "thought", "content": "think", "tokens": 10},
                {"type": "answer", "content": "42.5", "tokens": 0},
            ],
        },
    }
    assert normalized_success(payload, task) is True
    rows = build_core_dataset([payload], {"t1": task}, checkpoints=("k1",))
    assert len(rows) == 1
    assert rows[0]["label"] == 0
    assert rows[0]["label_strict"] == 1
    assert rows[0]["label_flipped"] is True
    flips = label_flip_summary([payload], {"t1": task})
    assert flips["n_flipped"] == 1
    assert flips["by_paradigm"]["plan"]["strict_failure"] == 1
    assert flips["by_paradigm"]["plan"]["normalized_failure"] == 0


def test_event_features_are_prefix_only_and_named():
    trace = [
        {"type": "thought", "content": "plan A", "tokens": 10},
        {"type": "action", "content": "read_file(a)", "tokens": 0},
        {"type": "observation", "content": "ERROR: missing", "tokens": 0},
        {"type": "thought", "content": "plan B", "tokens": 5},
        {"type": "action", "content": "finish(1)", "tokens": 0},
        {"type": "observation", "content": "ok", "tokens": 0},
    ]
    first = extract_event_features(trace, 1, 12)
    assert list(first) == list(EVENT_FEATURE_NAMES)
    assert first["last_step_error_obs"] == 1.0
    assert first["tool_action_share"] == 1.0
    assert first["max_action_run_share"] == 1.0
    assert first["action_type_entropy"] == 0.0
    second = extract_event_features(trace, 2, 12)
    assert second["last_step_error_obs"] == 0.0
    assert second["action_type_entropy"] > 0.0
    assert second["obs_chars_mean"] == 8.0


def test_bootstrap_holm_and_decision_diagnostics():
    y = np.array([1, 1, 0, 0, 1, 0, 1, 0])
    scores = np.array([0.9, 0.8, 0.2, 0.1, 0.7, 0.3, 0.6, 0.4])
    groups = np.array(["t1", "t2", "t3", "t4", "t1", "t2", "t3", "t4"])
    boot = bootstrap_metrics(y, scores, groups, n_boot=50, seed=0)
    assert boot["n_boot_ok"] > 0
    assert boot["auroc"] is not None
    assert boot["p_auprc_lift"] is not None
    adj = holm_adjust({"a": 0.01, "b": 0.04, "c": 0.2})
    assert adj["a"] <= adj["b"] <= adj["c"] <= 1.0
    rows = [{"total_steps": 3, "prefix_steps": 1}] * len(y)
    diag = decision_diagnostics(rows, y, scores, max_fpr=0.10)
    assert diag["status"] == "ok"
    assert 0.0 <= diag["fpr"] <= 0.10 + 1e-9
    assert diag["recall"] >= 0.0
