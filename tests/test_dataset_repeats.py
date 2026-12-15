import json
from pathlib import Path
from tempfile import TemporaryDirectory

from forecast.dataset import load_payloads_with_repeats


def _write(directory: str, name: str, payload: dict) -> None:
    (Path(directory) / name).write_text(json.dumps(payload), encoding="utf-8")


def test_filters_temperature_and_keeps_repeats():
    base = {
        "task_id": "a",
        "paradigm": "cot",
        "result": {"success": True},
        "config": {"temperature": 0.7},
    }
    with TemporaryDirectory() as d:
        _write(d, "1.json", {**base, "repeat": 1, "timestamp": "2026-01-01T00:00:01Z"})
        _write(d, "2.json", {**base, "repeat": 2, "timestamp": "2026-01-01T00:00:02Z"})
        _write(
            d,
            "3.json",
            {
                **base,
                "repeat": 3,
                "timestamp": "2026-01-01T00:00:03Z",
                "config": {"temperature": 0.0},
            },
        )
        payloads = load_payloads_with_repeats(d, temperature=0.7)
        keys = {(p["task_id"], p["paradigm"], p["repeat"]) for p in payloads}
        assert keys == {("a", "cot", 1), ("a", "cot", 2)}


def test_latest_payload_same_repeat_wins():
    base = {
        "task_id": "a",
        "paradigm": "react",
        "repeat": 1,
        "config": {"temperature": 0.7},
    }
    with TemporaryDirectory() as d:
        _write(
            d,
            "1.json",
            {**base, "timestamp": "2026-01-01T00:00:01Z", "result": {"success": False}},
        )
        _write(
            d,
            "2.json",
            {**base, "timestamp": "2026-01-01T00:00:02Z", "result": {"success": True}},
        )
        payloads = load_payloads_with_repeats(d, temperature=0.7)
        assert len(payloads) == 1
        assert payloads[0]["result"]["success"] is True
        assert payloads[0]["timestamp"] == "2026-01-01T00:00:02Z"
