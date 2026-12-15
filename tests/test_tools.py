"""Tests for the shared tools and their workspace boundary."""

from __future__ import annotations

from lab.tools import make_tools


def test_tools_stay_inside_workdir(tmp_path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    (work / "a.txt").write_text("hello", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    tools = make_tools(work)

    assert tools["read_file"]("a.txt") == "hello"
    assert tools["read_file"]("../secret.txt").startswith("ERROR:")
    assert tools["read_file"](str(tmp_path / "secret.txt")).startswith("ERROR:")
    assert tools["write_file"]("../evil.txt", "x").startswith("ERROR:")
    assert not (tmp_path / "evil.txt").exists()

    assert tools["write_file"]("sub/new.txt", "new").startswith("WROTE")
    assert (work / "sub" / "new.txt").read_text(encoding="utf-8") == "new"

    listing = tools["list_dir"](".")
    assert "a.txt" in listing
    assert "sub/" in listing


def test_run_test_reports_exit_code(tmp_path) -> None:
    (tmp_path / "test_sample.py").write_text(
        "def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8"
    )
    tools = make_tools(tmp_path)
    output = tools["run_test"](".")
    assert "exit_code=0" in output
