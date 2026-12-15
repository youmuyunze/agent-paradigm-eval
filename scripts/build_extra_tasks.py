"""Generate 24 extra tasks (8 no_tool + 8 one_lookup + 8 code_fix) for expansion validation."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
WORKSPACE = TASKS_DIR / "workspace"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def add_task(task: dict) -> dict:
    return {**task, "max_steps": 12}


def main() -> None:
    tasks: list[dict] = []

    # 8 no_tool tasks
    no_tool = [
        ("x1-001", "某数加 5 后乘以 3，再减去 12，结果是 30。这个数是多少？只回答数字。", "9"),
        ("x1-002", "甲有 12 个苹果，给乙 3 个后两人一样多。乙原来有多少个？只回答数字。", "6"),
        ("x1-003", "1 到 100 的页码中，数字 1 一共出现多少次？只回答数字。", "21"),
        ("x1-004", "三个连续偶数之和是 36，其中最大的数是多少？只回答数字。", "14"),
        ("x1-005", "把一根绳子剪成 5 段需要剪几次？只回答数字。", "4"),
        ("x1-006", "今天是星期三，100 天后是星期几？只回答星期（如星期一）。", "星期五"),
        (
            "x1-007",
            "一个三位数，各位数字之和是 18，十位数字是 5，百位数字比个位数字大 1。这个数是多少？只回答数字。",
            "756",
        ),
        (
            "x1-008",
            "5 台机器 5 分钟生产 5 个零件，那么 100 台机器生产 100 个零件需要多少分钟？只回答数字。",
            "5",
        ),
    ]
    for task_id, prompt, expected in no_tool:
        tasks.append(
            add_task(
                {
                    "id": task_id,
                    "bucket": "no_tool",
                    "prompt": prompt,
                    "grader": "exact",
                    "expected": expected,
                }
            )
        )

    # 8 one_lookup tasks
    lookup = [
        (
            "x2-001",
            "读取 tasks/workspace/x2-001/data.csv，求总金额（price×qty 之和），只回答数字，保留两位小数。",
            "100.30",
        ),
        (
            "x2-002",
            "读取 tasks/workspace/x2-002 下的 README.txt，按其中 data_files 指定的文件读取，求 value 列的最大值。只回答数字。",
            "97",
        ),
        (
            "x2-003",
            "读取 tasks/workspace/x2-003/records.jsonl，求 active 为 true 的记录的 score 平均值，只回答数字，保留两位小数。",
            "32.50",
        ),
        (
            "x2-004",
            "读取 tasks/workspace/x2-004/stock.csv，按 sku 汇总 change 的总和，求绝对值最大的 sku 对应的汇总值。只回答数字。",
            "9",
        ),
        (
            "x2-005",
            "读取 tasks/workspace/x2-005/grades.csv，求 subject=math 的成绩中位数（偶数个取中间两数平均），只回答数字，保留两位小数。",
            "85.00",
        ),
        (
            "x2-006",
            "读取 tasks/workspace/x2-006/sales.csv，求 region=north 且 month>=2 的 amount 总和。只回答数字。",
            "450",
        ),
        (
            "x2-007",
            "读取 tasks/workspace/x2-007/data 目录中的 part_a.txt 与 part_b.txt，求两个文件中所有整数之和。只回答数字。",
            "27",
        ),
        (
            "x2-008",
            "读取 tasks/workspace/x2-008/prices.txt，求最贵商品的价格。只回答数字，保留两位小数。",
            "19.80",
        ),
    ]
    for task_id, prompt, expected in lookup:
        tasks.append(
            add_task(
                {
                    "id": task_id,
                    "bucket": "one_lookup",
                    "prompt": prompt,
                    "grader": "exact",
                    "expected": expected,
                }
            )
        )

    write_text(
        WORKSPACE / "x2-001" / "data.csv",
        "item,price,qty\npen,12.50,3\nbook,8.20,4\nbag,15.00,2\n",
    )
    write_text(WORKSPACE / "x2-002" / "README.txt", "data_files: result.csv\nignore: old.csv\n")
    write_text(
        WORKSPACE / "x2-002" / "result.csv",
        "name,value\na,12\nb,97\nc,45\n",
    )
    write_text(
        WORKSPACE / "x2-002" / "old.csv",
        "name,value\nold1,999\nold2,888\n",
    )
    records = [
        {"user": "a", "score": 10, "active": True},
        {"user": "b", "score": 20, "active": False},
        {"user": "c", "score": 30, "active": True},
        {"user": "d", "score": 40, "active": True},
        {"user": "e", "score": 50, "active": True},
    ]
    write_text(
        WORKSPACE / "x2-003" / "records.jsonl",
        "\n".join(json.dumps(r) for r in records) + "\n",
    )
    write_text(
        WORKSPACE / "x2-004" / "stock.csv",
        "date,sku,change\n2024-01-01,A,-5\n2024-01-02,B,4\n2024-01-03,C,7\n"
        "2024-01-04,A,3\n2024-01-05,B,5\n2024-01-06,C,-10\n",
    )
    write_text(
        WORKSPACE / "x2-005" / "grades.csv",
        "name,subject,score\na,math,80\nb,math,90\nc,math,70\nd,math,100\ne,english,99\n",
    )
    write_text(
        WORKSPACE / "x2-006" / "sales.csv",
        "region,month,amount\nnorth,1,100\nnorth,2,250\nnorth,3,150\n"
        "south,2,300\nnorth,4,50\nsouth,3,200\n",
    )
    write_text(WORKSPACE / "x2-007" / "data" / "part_a.txt", "3 5 7\n")
    write_text(WORKSPACE / "x2-007" / "data" / "part_b.txt", "2 4 6\n")
    write_text(
        WORKSPACE / "x2-008" / "prices.txt",
        "A:12.30\nB:19.80\nC:7.05\n",
    )

    # 8 code_fix tasks
    code = [
        (
            "x3-001",
            "修复 tasks/workspace/x3-001 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "clamp_utils.py",
            "def clamp(x, lo, hi):\n    return min(lo, max(hi, x))\n",
            "from clamp_utils import clamp\n\n\ndef test_clamp():\n"
            "    assert clamp(5, 0, 10) == 5\n"
            "    assert clamp(-1, 0, 10) == 0\n"
            "    assert clamp(11, 0, 10) == 10\n",
        ),
        (
            "x3-002",
            "修复 tasks/workspace/x3-002 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "palindrome.py",
            "def is_palindrome(s):\n    return s == s[::-1]\n",
            "from palindrome import is_palindrome\n\n\ndef test_palindrome():\n"
            "    assert is_palindrome(\"A man, a plan, a canal: Panama\")\n"
            "    assert not is_palindrome(\"race a car\")\n"
            "    assert is_palindrome(\"\")\n",
        ),
        (
            "x3-003",
            "修复 tasks/workspace/x3-003 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "binary_utils.py",
            "def count_ones(n):\n    return bin(n).count(\"0\") - 1\n",
            "from binary_utils import count_ones\n\n\ndef test_count_ones():\n"
            "    assert count_ones(0) == 0\n"
            "    assert count_ones(1) == 1\n"
            "    assert count_ones(7) == 3\n"
            "    assert count_ones(8) == 1\n",
        ),
        (
            "x3-004",
            "修复 tasks/workspace/x3-004 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "fizz.py",
            "def fizzbuzz_list(n):\n"
            "    out = []\n"
            "    for i in range(1, n + 1):\n"
            "        if i % 3 == 0:\n"
            "            out.append(\"Fizz\")\n"
            "        elif i % 5 == 0:\n"
            "            out.append(\"Buzz\")\n"
            "        elif i % 15 == 0:\n"
            "            out.append(\"FizzBuzz\")\n"
            "        else:\n"
            "            out.append(str(i))\n"
            "    return out\n",
            "from fizz import fizzbuzz_list\n\n\ndef test_fizzbuzz():\n"
            "    assert fizzbuzz_list(15)[14] == \"FizzBuzz\"\n"
            "    assert fizzbuzz_list(5) == [\"1\", \"2\", \"Fizz\", \"4\", \"Buzz\"]\n",
        ),
        (
            "x3-005",
            "修复 tasks/workspace/x3-005 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "matrix_utils.py",
            "def transpose(m):\n    return [row[:] for row in m]\n",
            "from matrix_utils import transpose\n\n\ndef test_transpose():\n"
            "    assert transpose([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]\n",
        ),
        (
            "x3-006",
            "修复 tasks/workspace/x3-006 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "date_utils.py",
            "def days_in_month(year, month):\n"
            "    if month in (1, 3, 5, 7, 8, 10, 12):\n"
            "        return 31\n"
            "    if month in (4, 6, 9, 11):\n"
            "        return 30\n"
            "    return 28\n",
            "from date_utils import days_in_month\n\n\ndef test_days_in_month():\n"
            "    assert days_in_month(2024, 2) == 29\n"
            "    assert days_in_month(2023, 2) == 28\n"
            "    assert days_in_month(2024, 4) == 30\n",
        ),
        (
            "x3-007",
            "修复 tasks/workspace/x3-007 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "merge_utils.py",
            "def deep_merge(a, b):\n    out = dict(a)\n    out.update(b)\n    return out\n",
            "from merge_utils import deep_merge\n\n\ndef test_deep_merge():\n"
            "    a = {\"x\": {\"a\": 1, \"b\": 2}, \"y\": 3}\n"
            "    b = {\"x\": {\"b\": 20, \"c\": 30}, \"z\": 4}\n"
            "    out = deep_merge(a, b)\n"
            "    assert out == {\"x\": {\"a\": 1, \"b\": 20, \"c\": 30}, \"y\": 3, \"z\": 4}\n",
        ),
        (
            "x3-008",
            "修复 tasks/workspace/x3-008 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "fib_utils.py",
            "def fib(n):\n    a, b = 0, 1\n    for _ in range(n + 1):\n        a, b = b, a + b\n    return a\n",
            "from fib_utils import fib\n\n\ndef test_fib():\n"
            "    assert fib(0) == 0\n"
            "    assert fib(1) == 1\n"
            "    assert fib(5) == 5\n"
            "    assert fib(10) == 55\n",
        ),
    ]
    for task_id, prompt, filename, source, test_source in code:
        repo = f"tasks/workspace/{task_id}"
        write_text(WORKSPACE / task_id / filename, source)
        test_name = filename.replace(".py", "_test.py")
        write_text(WORKSPACE / task_id / f"test_{test_name}", test_source)
        tasks.append(
            add_task(
                {
                    "id": task_id,
                    "bucket": "code_fix",
                    "prompt": prompt,
                    "repo": repo,
                    "grader": "pytest",
                    "expected": "all tests pass",
                }
            )
        )

    extra_path = TASKS_DIR / "extra_tasks.jsonl"
    extra_path.write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n",
        encoding="utf-8",
    )

    combined: list[dict] = []
    for name in ("tasks.jsonl", "hard_tasks.jsonl", "extra_tasks.jsonl"):
        path = TASKS_DIR / name
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                combined.append(json.loads(line))
    expanded = TASKS_DIR / "all_tasks_expanded.jsonl"
    expanded.write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in combined) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {extra_path} ({len(tasks)} tasks)")
    print(f"wrote {expanded} ({len(combined)} tasks)")


if __name__ == "__main__":
    main()
