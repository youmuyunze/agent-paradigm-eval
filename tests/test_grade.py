"""Tests for the paradigm-independent grader."""

from __future__ import annotations

from eval.grade import grade


def test_exact_ignores_case_and_whitespace(tmp_path) -> None:
    task = {
        "id": "b1-test",
        "bucket": "no_tool",
        "prompt": "x",
        "grader": "exact",
        "expected": "Q2",
    }
    assert grade(task, {"answer": " q2 \n"}, tmp_path) is True
    assert grade(task, {"answer": "Q3"}, tmp_path) is False


def test_pytest_grader_runs_inside_repo_copy(tmp_path) -> None:
    repo = tmp_path / "tasks" / "workspace" / "fix-1"
    repo.mkdir(parents=True)
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        encoding="utf-8",
    )
    task = {
        "id": "fix-1",
        "bucket": "code_fix",
        "prompt": "fix",
        "grader": "pytest",
        "repo": "tasks/workspace/fix-1",
    }
    assert grade(task, {"answer": "DONE"}, tmp_path) is True

    (repo / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    assert grade(task, {"answer": "DONE"}, tmp_path) is False
