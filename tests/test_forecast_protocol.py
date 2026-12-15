from forecast.features import (
    ALL_CHECKPOINTS,
    CHECKPOINTS,
    FEATURE_NAMES,
    ONLINE_CHECKPOINTS,
    OUTCOME_ADJACENT_FEATURES,
    PRIMARY_FEATURE_NAMES,
    build_rows_for_payload,
    checkpoint_prefix_steps,
)


def test_online_checkpoint_is_only_available_once_reached():
    assert checkpoint_prefix_steps("k1", 1) == 1
    assert checkpoint_prefix_steps("k2", 1) is None
    assert checkpoint_prefix_steps("k3", 5) == 3
    assert checkpoint_prefix_steps("p50", 3) == 2
    assert checkpoint_prefix_steps("last", 7) == 7
    assert ALL_CHECKPOINTS == ONLINE_CHECKPOINTS + CHECKPOINTS


def test_primary_features_exclude_outcome_adjacent_features():
    assert set(OUTCOME_ADJACENT_FEATURES).issubset(set(FEATURE_NAMES))
    assert not set(PRIMARY_FEATURE_NAMES) & set(OUTCOME_ADJACENT_FEATURES)
    assert len(PRIMARY_FEATURE_NAMES) == len(FEATURE_NAMES) - len(OUTCOME_ADJACENT_FEATURES)


def test_build_rows_online_skips_prefixes_not_reached_and_keeps_bucket():
    payload = {
        "task_id": "t1",
        "paradigm": "react",
        "task": {"bucket": "no_tool"},
        "config": {"max_steps": 12},
        "result": {
            "success": True,
            "steps": 2,
            "failure_label": "success",
            "trace": [
                {"type": "thought", "content": "a", "tokens": 1},
                {"type": "action", "content": "finish(x)", "tokens": 0},
                {"type": "answer", "content": "x", "tokens": 0},
                {"type": "thought", "content": "b", "tokens": 2},
                {"type": "answer", "content": "y", "tokens": 0},
            ],
        },
    }
    rows = build_rows_for_payload(payload, checkpoints=("k1", "k2", "k3", "last"))
    assert [row["checkpoint"] for row in rows] == ["k1", "k2", "last"]
    assert all(row["bucket"] == "no_tool" for row in rows)
    assert rows[0]["prefix_steps"] == 1
    assert rows[1]["prefix_steps"] == 2
    assert rows[2]["checkpoint_kind"] == "offline"
