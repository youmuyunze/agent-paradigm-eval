"""Unit tests for framework adapter helpers (no network calls)."""

from __future__ import annotations

import time

from frameworks.langchain_common import content_text, convert_langchain_messages


def test_content_text_handles_string_and_blocks():
    assert content_text("hello") == "hello"
    assert content_text([{"type": "text", "text": "a"}, {"text": "b"}]) == "a\nb"
    assert content_text(None) == ""


def test_convert_langchain_messages():
    from langchain_core.messages import AIMessage, ToolMessage

    messages = [
        AIMessage(
            content="读文件",
            tool_calls=[{"name": "read_file", "args": {"path": "x.txt"}, "id": "call_1"}],
        ),
        ToolMessage(content="file body", tool_call_id="call_1"),
        AIMessage(content="FINAL: 42"),
    ]
    result = convert_langchain_messages(messages, max_steps=12, started=time.perf_counter())
    assert result["steps"] == 2
    assert result["answer"] == "42"
    assert result["failure_label"] == ""
    assert [e["type"] for e in result["trace"]] == [
        "thought",
        "action",
        "observation",
        "thought",
        "answer",
    ]
    assert result["trace"][1]["content"].startswith("read_file(")
    assert result["trace"][2]["content"] == "file body"


def test_convert_langchain_messages_incomplete():
    from langchain_core.messages import AIMessage

    messages = [
        AIMessage(
            content="",
            tool_calls=[{"name": "list_dir", "args": {"path": "."}, "id": "call_1"}],
        )
    ]
    result = convert_langchain_messages(messages, max_steps=1, started=time.perf_counter())
    assert result["steps"] == 1
    assert result["failure_label"] == "max_steps"
    assert result["answer"] == ""
