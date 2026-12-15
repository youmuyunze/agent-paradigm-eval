"""Paradigm-independent grading."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def normalize_exact(value: str) -> str:
    return str(value).strip().casefold()


def grade(task: dict, result: dict, workdir: str | Path) -> bool:
    """Return True when the task's grader passes for this result."""
    workdir = Path(workdir)
    grader = task.get("grader")

    if grader == "exact":
        if "expected" not in task:
            return False
        return normalize_exact(result.get("answer", "")) == normalize_exact(task["expected"])

    if grader == "pytest":
        repo = task.get("repo")
        if repo:
            target = (workdir / repo).resolve()
            try:
                target.relative_to(workdir.resolve())
            except ValueError:
                return False
        else:
            target = workdir.resolve()
        if not target.exists():
            return False
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "."],
                cwd=str(target),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
        except Exception:
            return False
        return proc.returncode == 0

    if grader == "script":
        script = workdir / "tasks" / "graders" / f"{task.get('id')}.py"
        if not script.exists():
            return False
        try:
            proc = subprocess.run(
                [sys.executable, str(script), str(result.get("answer", ""))],
                cwd=str(workdir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
        except Exception:
            return False
        return proc.returncode == 0

    raise ValueError(f"unknown grader: {grader!r}")
