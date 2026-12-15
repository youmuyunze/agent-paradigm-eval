"""CLI runner: tasks x paradigms -> grade -> trace JSON -> summary table."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from eval.grade import grade
from frameworks import autogen_react, langchain_plan, langchain_react
from lab import cot_bare, plan_bare, react_bare
from lab.llm import LLM, load_env
from lab.tools import make_tools

ROOT = Path(__file__).resolve().parents[1]
PARADIGMS = {
    "cot": cot_bare.run,
    "react": react_bare.run,
    "plan": plan_bare.run,
    "langchain_react": langchain_react.run,
    "langchain_plan": langchain_plan.run,
    "autogen_react": autogen_react.run,
}


def resolve_input_path(value: str, default: Path) -> Path:
    if not value:
        return default
    path = Path(value)
    if path.is_absolute():
        return path
    if path.exists():
        return path.resolve()
    candidate = ROOT / path
    if candidate.exists():
        return candidate.resolve()
    return path.resolve()


def load_tasks(path: str | Path) -> list[dict]:
    path = Path(path)
    tasks: list[dict] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                task = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(task, dict):
                raise ValueError(f"{path}:{line_no}: task must be a JSON object")
            for key in ("id", "bucket", "prompt", "grader"):
                if key not in task:
                    raise ValueError(f"{path}:{line_no}: missing field {key!r}")
            if task["grader"] not in ("exact", "script", "pytest"):
                raise ValueError(f"{path}:{line_no}: unknown grader {task['grader']!r}")
            if task["grader"] == "exact" and "expected" not in task:
                raise ValueError(f"{path}:{line_no}: exact task needs expected")
            if task["grader"] == "pytest" and not task.get("repo"):
                raise ValueError(f"{path}:{line_no}: pytest task needs repo")
            if task["id"] in seen:
                raise ValueError(f"{path}:{line_no}: duplicate id {task['id']!r}")
            seen.add(task["id"])
            task.setdefault("max_steps", 12)
            tasks.append(task)
    if not tasks:
        raise ValueError(f"{path}: no tasks")
    return tasks


def prepare_workdir(task: dict, root: Path):
    """Return (tempdir_or_None, workdir) for one run."""
    repo = task.get("repo")
    if not repo:
        return None, root
    repo_path = Path(repo)
    if repo_path.is_absolute():
        raise ValueError(f"repo must be relative: {repo}")
    source = (root / repo_path).resolve()
    try:
        rel = source.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"repo escapes project root: {repo}") from exc
    if not source.exists():
        raise FileNotFoundError(f"repo does not exist: {repo}")
    temp = tempfile.TemporaryDirectory(prefix="agent_paradigm_eval_")
    target = Path(temp.name) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        source,
        target,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".git"),
    )
    return temp, Path(temp.name)


def exception_result(exc: Exception, started: float) -> dict:
    return {
        "success": False,
        "answer": "",
        "trace": [
            {
                "type": "observation",
                "content": f"ERROR: {type(exc).__name__}: {exc}",
                "tokens": 0,
            }
        ],
        "steps": 0,
        "tokens_prompt": 0,
        "tokens_completion": 0,
        "wall_seconds": time.perf_counter() - started,
        "failure_label": "other",
        "flags": ["exception"],
    }


def run_one(
    task: dict,
    paradigm_name: str,
    paradigm_fn,
    llm: LLM,
    root: Path,
    out_dir: Path,
    run_stamp: str,
    repeat_index: int,
):
    temp = None
    started = time.perf_counter()
    try:
        temp, workdir = prepare_workdir(task, root)
        tools = make_tools(workdir)
        try:
            result = paradigm_fn(task, tools, llm)
        except Exception as exc:
            result = exception_result(exc, started)

        try:
            success = grade(task, result, workdir)
        except Exception as exc:
            success = False
            result.setdefault("flags", []).append("grade_error")
            result["trace"].append(
                {
                    "type": "observation",
                    "content": f"ERROR: grade failed: {type(exc).__name__}: {exc}",
                    "tokens": 0,
                }
            )
            result["failure_label"] = result.get("failure_label") or "other"

        result["success"] = bool(success)
        if success:
            result["failure_label"] = "success"
        elif not result.get("failure_label") or result.get("failure_label") == "success":
            result["failure_label"] = "wrong_answer"
        result.setdefault("flags", [])
        result.setdefault("wall_seconds", 0.0)
        result.setdefault("steps", 0)
        result.setdefault("tokens_prompt", 0)
        result.setdefault("tokens_completion", 0)
        result.setdefault("answer", "")
        result.setdefault("trace", [])

        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "task_id": task["id"],
            "paradigm": paradigm_name,
            "repeat": repeat_index,
            "model": getattr(llm, "model", None),
            "config": {
                "base_url": getattr(llm, "base_url", None),
                "temperature": getattr(llm, "temperature", 0.0),
                "max_steps": task.get("max_steps", 12),
            },
            "task": task,
            "result": result,
        }

        out_path = out_dir / (
            f"{run_stamp}_{task['id']}_{paradigm_name}_r{repeat_index}.json"
        )
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload
    finally:
        if temp is not None:
            temp.cleanup()


def summarize_rows(rows: list[dict]) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["paradigm"]].append(row["result"])
    summary = {}
    for paradigm_name, results in groups.items():
        n = len(results)
        total_tokens = [
            result.get("tokens_prompt", 0) + result.get("tokens_completion", 0)
            for result in results
        ]
        labels = Counter(result.get("failure_label", "") for result in results)
        summary[paradigm_name] = {
            "n": n,
            "success_rate": sum(1 for r in results if r.get("success")) / n if n else 0.0,
            "avg_total_tokens": sum(total_tokens) / n if n else 0.0,
            "avg_wall_seconds": sum(r.get("wall_seconds", 0.0) for r in results) / n if n else 0.0,
            "avg_steps": sum(r.get("steps", 0) for r in results) / n if n else 0.0,
            "failure_labels": dict(labels),
        }
    return summary


def print_summary(summary: dict, order: list[str]) -> None:
    print("\nSUMMARY")
    print(
        f"{'paradigm':<8} {'n':>3} {'success_rate':>12} {'avg_total_tokens':>16} "
        f"{'avg_wall_seconds':>16} {'avg_steps':>10}  failure_labels"
    )
    for name in order:
        if name not in summary:
            continue
        row = summary[name]
        print(
            f"{name:<8} {row['n']:>3} {row['success_rate']:>12.3f} "
            f"{row['avg_total_tokens']:>16.1f} {row['avg_wall_seconds']:>16.3f} "
            f"{row['avg_steps']:>10.2f}  {row['failure_labels']}"
        )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", default=r"tasks/tasks.jsonl")
    parser.add_argument("--paradigms", default="cot,react,plan")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="Override LLM temperature (default: LLM.from_env default 0.0).",
    )
    parser.add_argument("--out-dir", default=str(ROOT / "runs"))
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    load_env()

    names = [name.strip().lower() for name in args.paradigms.split(",") if name.strip()]
    if not names:
        raise SystemExit("no paradigms selected")
    invalid = [name for name in names if name not in PARADIGMS]
    if invalid:
        raise SystemExit(
            f"unknown paradigm(s): {', '.join(invalid)}. Available: {', '.join(PARADIGMS)}"
        )
    if args.repeat < 1:
        raise SystemExit("--repeat must be >= 1")

    tasks_path = resolve_input_path(args.tasks, ROOT / "tasks" / "tasks.jsonl")
    tasks = load_tasks(tasks_path)
    llm = LLM.from_env()
    if args.temperature is not None:
        llm.temperature = float(args.temperature)
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = (Path.cwd() / out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    run_stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    rows: list[dict] = []
    for task in tasks:
        for name in names:
            for repeat_index in range(1, args.repeat + 1):
                row = run_one(
                    task,
                    name,
                    PARADIGMS[name],
                    llm,
                    ROOT,
                    out_dir,
                    run_stamp,
                    repeat_index,
                )
                rows.append(row)
                result = row["result"]
                total_tokens = result.get("tokens_prompt", 0) + result.get("tokens_completion", 0)
                print(
                    f"RUN {task['id']} {name} r{repeat_index} "
                    f"success={result.get('success')} label={result.get('failure_label')} "
                    f"steps={result.get('steps', 0)} tokens={total_tokens} "
                    f"time={result.get('wall_seconds', 0.0):.2f}s"
                )

    print_summary(summarize_rows(rows), names)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
