"""Parser tests for CoT / ReAct / Plan helpers."""

from __future__ import annotations

import pytest

from lab.common import extract_plan, parse_action, parse_final, parse_finish_value


def test_parse_final_uses_last_line() -> None:
    text = "FINAL: wrong\nmore words\nFINAL: 42\n"
    assert parse_final(text) == "42"
    assert parse_final("no final marker here") is None


def test_parse_action_tool_and_finish() -> None:
    text = (
        "Thought: I should read the file.\n"
        'Action: read_file({"path": "a.txt"})\n'
    )
    assert parse_action(text) == ("read_file", '{"path": "a.txt"}')

    assert parse_action('Thought: done\nAction: finish("Q2")') == ("finish", '"Q2"')
    assert parse_action("Thought: no action") is None


def test_parse_finish_value() -> None:
    assert parse_finish_value("Q2") == "Q2"
    assert parse_finish_value('"Q2"') == "Q2"
    assert parse_finish_value('{"answer": "42"}') == "42"
    assert parse_finish_value("") == ""


def test_extract_plan_plain_fenced_and_dict() -> None:
    plain = '[{"id":1,"goal":"read"},{"id":2,"goal":"answer"}]'
    assert extract_plan(plain) == [
        {"id": 1, "goal": "read"},
        {"id": 2, "goal": "answer"},
    ]

    fenced = "```json\n" + plain + "\n```"
    assert len(extract_plan(fenced)) == 2

    wrapped = '{"steps": [{"id": 1, "goal": "read"}]}'
    assert extract_plan(wrapped) == [{"id": 1, "goal": "read"}]

    with pytest.raises(ValueError):
        extract_plan("not json at all")
    with pytest.raises(ValueError):
        extract_plan('[{"id":1}]')
