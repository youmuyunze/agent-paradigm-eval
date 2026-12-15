import json

from forecast.dataset import build_dataset, load_payloads, write_dataset
from forecast.features import (
    CHECKPOINTS,
    FEATURE_NAMES,
    build_rows_for_payload,
    checkpoint_steps,
    extract_features,
    split_trace_steps,
)


def _sample_trace():
    return [
        {"type": "thought", "content": "T1", "tokens": 10},
        {"type": "action", "content": "list_dir(.)", "tokens": 0},
        {"type": "observation", "content": "ERROR: missing", "tokens": 0},
        {"type": "thought", "content": "T2", "tokens": 20},
        {"type": "action", "content": "finish(42)", "tokens": 0},
        {"type": "answer", "content": "42", "tokens": 0},
    ]


def test_split_trace_steps_attaches_events_to_model_step():
    steps = split_trace_steps(_sample_trace())
    assert len(steps) == 2
    assert [event["type"] for event in steps[0]] == ["thought", "action", "observation"]
    assert [event["type"] for event in steps[1]] == ["thought", "action", "answer"]


def test_checkpoint_steps():
    assert [checkpoint_steps(c, 12) for c in CHECKPOINTS] == [1, 3, 6, 9, 12]
    assert [checkpoint_steps(c, 1) for c in CHECKPOINTS] == [1, 1, 1, 1, 1]
    assert [checkpoint_steps(c, 4) for c in ("p25", "p50", "p75")] == [1, 2, 3]


def test_extract_features_uses_only_prefix():
    trace = _sample_trace()
    first = extract_features(trace, 1, 12)
    assert list(first) == FEATURE_NAMES
    assert first["progress_ratio"] == 1 / 12
    assert first["tokens_latest"] == 10
    assert first["tokens_cum"] == 10
    assert first["token_growth_ratio"] == 1.0
    assert first["n_tool_actions"] == 1
    assert first["error_obs_rate"] == 1.0
    assert first["has_answer"] == 0

    last = extract_features(trace, 2, 12)
    assert last["tokens_latest"] == 20
    assert last["tokens_cum"] == 30
    assert last["token_growth_ratio"] == 2.0
    assert last["n_tool_actions"] == 1
    assert last["has_answer"] == 1


def test_extract_features_plan_parse_failure_and_success():
    failed = [
        {"type": "plan", "content": "27", "tokens": 5},
        {"type": "observation", "content": "ERROR: plan_parse_error: plan must be a JSON array", "tokens": 0},
    ]
    f_failed = extract_features(failed, 1, 12)
    assert f_failed["plan_parse_failed"] == 1.0
    assert f_failed["plan_step_count"] == 0.0

    ok = [
        {
            "type": "plan",
            "content": json.dumps([{"goal": "list files"}, {"goal": "read a"}]),
            "tokens": 5,
        },
        {"type": "thought", "content": "STEP_DONE 1", "tokens": 2},
        {"type": "observation", "content": "ok", "tokens": 0},
        {"type": "answer", "content": "a", "tokens": 0},
    ]
    f_ok = extract_features(ok, 2, 12)
    assert f_ok["plan_parse_failed"] == 0.0
    assert f_ok["plan_step_count"] == 2.0
    assert f_ok["step_done_count"] == 1.0
    assert f_ok["has_answer"] == 1.0


def test_build_rows_for_payload_creates_checkpoint_rows_with_label():
    payload = {
        "task_id": "t1",
        "paradigm": "react",
        "timestamp": "2026-01-01T00:00:00",
        "repeat": 1,
        "config": {"max_steps": 12},
        "result": {
            "success": False,
            "failure_label": "max_steps",
            "steps": 2,
            "trace": _sample_trace(),
        },
    }
    rows = build_rows_for_payload(payload)
    assert len(rows) == len(CHECKPOINTS)
    assert rows[0]["checkpoint"] == "first" and rows[0]["prefix_steps"] == 1
    assert rows[-1]["checkpoint"] == "last" and rows[-1]["prefix_steps"] == 2
    assert all(row["label"] == 1 for row in rows)
    assert all(row["total_steps"] == 2 for row in rows)


def test_load_payloads_keeps_latest_per_task_paradigm(tmp_path):
    def write_payload(name, timestamp, success):
        payload = {
            "task_id": "t1",
            "paradigm": "cot",
            "timestamp": timestamp,
            "repeat": 1,
            "config": {"max_steps": 12},
            "result": {
                "success": success,
                "failure_label": "success" if success else "wrong_answer",
                "steps": 1,
                "trace": [
                    {"type": "thought", "content": "T", "tokens": 10},
                    {"type": "answer", "content": "x", "tokens": 0},
                ],
            },
        }
        (tmp_path / name).write_text(json.dumps(payload), encoding="utf-8")

    write_payload("old.json", "2026-01-01T00:00:00", True)
    write_payload("new.json", "2026-01-02T00:00:00", False)
    payloads = load_payloads(tmp_path)
    assert len(payloads) == 1
    assert payloads[0]["timestamp"] == "2026-01-02T00:00:00"
    rows = build_dataset(payloads)
    assert len(rows) == 5
    assert rows[0]["label"] == 1
    out = tmp_path / "features.jsonl"
    assert write_dataset(rows, out) == 5
    assert len(out.read_text(encoding="utf-8").splitlines()) == 5
