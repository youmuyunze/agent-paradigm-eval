"""Unit tests for the three bare loops using a fake LLM (no API calls)."""

from __future__ import annotations

from lab.cot_bare import run as cot_run
from lab.llm import LLMResponse
from lab.plan_bare import run as plan_run
from lab.react_bare import run as react_run
from lab.tools import make_tools


class FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def chat(self, messages):
        self.calls += 1
        content = self._responses.pop(0)
        return LLMResponse(content=content, prompt_tokens=10, completion_tokens=5)


def test_cot_run_parses_final(tmp_path) -> None:
    llm = FakeLLM(["思考过程\nFINAL: 33"])
    task = {"id": "t", "prompt": "x", "grader": "exact", "expected": "33", "max_steps": 12}
    result = cot_run(task, make_tools(tmp_path), llm)
    assert result["answer"] == "33"
    assert result["steps"] == 1
    assert result["tokens_prompt"] == 10
    assert result["tokens_completion"] == 5
    assert result["failure_label"] == ""


def test_react_run_loops_with_tool_then_finish(tmp_path) -> None:
    (tmp_path / "data.txt").write_text("Q2", encoding="utf-8")
    llm = FakeLLM(
        [
            'Thought: read it\nAction: read_file({"path": "data.txt"})',
            "Thought: done\nAction: finish(Q2)",
        ]
    )
    task = {"id": "t", "prompt": "x", "grader": "exact", "expected": "Q2", "max_steps": 12}
    result = react_run(task, make_tools(tmp_path), llm)
    assert result["answer"] == "Q2"
    assert result["steps"] == 2
    assert result["tokens_prompt"] == 20
    assert result["failure_label"] == ""
    assert any(item["content"] == "Q2" for item in result["trace"])


def test_react_repeated_action_sets_flag(tmp_path) -> None:
    llm = FakeLLM(
        [
            'Thought: a\nAction: list_dir({"path": "."})',
            'Thought: b\nAction: list_dir({"path": "."})',
            "Thought: done\nAction: finish(ok)",
        ]
    )
    task = {"id": "t", "prompt": "x", "grader": "exact", "expected": "ok", "max_steps": 12}
    result = react_run(task, make_tools(tmp_path), llm)
    assert result["answer"] == "ok"
    assert "repeated_action" in result["flags"]


def test_plan_run_parses_plan_and_finishes(tmp_path) -> None:
    (tmp_path / "data.txt").write_text("A", encoding="utf-8")
    llm = FakeLLM(
        [
            '[{"id":1,"goal":"read data"}]',
            'Action: read_file({"path": "data.txt"})',
            "STEP_DONE",
            "Action: finish(A)",
        ]
    )
    task = {"id": "t", "prompt": "x", "grader": "exact", "expected": "A", "max_steps": 12}
    result = plan_run(task, make_tools(tmp_path), llm)
    assert result["answer"] == "A"
    assert result["steps"] == 4
    assert result["planner_tokens_prompt"] == 10
    assert result["executor_tokens_prompt"] == 30
    assert result["failure_label"] == ""
    assert any(item["type"] == "plan" for item in result["trace"])


def test_plan_parse_error(tmp_path) -> None:
    llm = FakeLLM(["not json"])
    task = {"id": "t", "prompt": "x", "grader": "exact", "expected": "A", "max_steps": 12}
    result = plan_run(task, make_tools(tmp_path), llm)
    assert result["failure_label"] == "plan_parse_error"
    assert result["steps"] == 1
