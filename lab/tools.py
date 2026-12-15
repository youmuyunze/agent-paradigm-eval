"""Shared tools bound to one per-run working directory."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _resolve(root: Path, path: str | os.PathLike) -> Path:
    raw = Path(path)
    if raw.is_absolute():
        raise ValueError("absolute paths are not allowed")
    root = root.resolve()
    candidate = (root / raw).resolve()
    candidate.relative_to(root)  # raises ValueError when escaping the workspace
    return candidate


def make_tools(workdir: str | os.PathLike) -> dict:
    root = Path(workdir).resolve()

    def read_file(path: str) -> str:
        try:
            target = _resolve(root, path)
            if not target.exists():
                return f"ERROR: file not found: {path}"
            if not target.is_file():
                return f"ERROR: not a file: {path}"
            return target.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            return f"ERROR: read_file failed: {exc}"

    def list_dir(path: str = ".") -> str:
        try:
            target = _resolve(root, path)
            if not target.exists():
                return f"ERROR: path not found: {path}"
            if not target.is_dir():
                return f"ERROR: not a directory: {path}"
            entries = sorted(target.iterdir(), key=lambda item: item.name.lower())
            lines = [item.name + ("/" if item.is_dir() else "") for item in entries]
            return "\n".join(lines) if lines else "(empty)"
        except Exception as exc:
            return f"ERROR: list_dir failed: {exc}"

    def write_file(path: str, content: str) -> str:
        try:
            target = _resolve(root, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(content), encoding="utf-8")
            return f"WROTE {path}"
        except Exception as exc:
            return f"ERROR: write_file failed: {exc}"

    def run_test(path: str = ".") -> str:
        try:
            target = _resolve(root, path)
            if not target.exists():
                return f"ERROR: path not found: {path}"
            rel = target.relative_to(root)
            rel_arg = str(rel) if str(rel) != "." else "."
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", rel_arg],
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            output = ((proc.stdout or "") + (proc.stderr or "")).strip()
            if len(output) > 4000:
                output = output[:4000] + "\n...[truncated]"
            return f"exit_code={proc.returncode}\n{output}"
        except subprocess.TimeoutExpired:
            return "ERROR: pytest timed out after 60 seconds"
        except Exception as exc:
            return f"ERROR: run_test failed: {exc}"

    return {
        "read_file": read_file,
        "list_dir": list_dir,
        "write_file": write_file,
        "run_test": run_test,
    }
