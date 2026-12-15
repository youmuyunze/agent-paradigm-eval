"""Generate 32 extra tasks round 2: 12 no_tool + 12 one_lookup + 8 code_fix."""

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

    no_tool = [
        ("y1-001", "一个数加上它的 3 倍等于 48，这个数是多少？只回答数字。", "12"),
        ("y1-002", "小明有 3 盒铅笔，每盒 12 支；送给同学 7 支后还剩多少支？只回答数字。", "29"),
        ("y1-003", "一件商品原价 80 元，先打八折再减 5 元，最终价格是多少？只回答数字。", "59"),
        ("y1-004", "从 1 加到 20 的和是多少？只回答数字。", "210"),
        ("y1-005", "一个长方形长 9 厘米、宽 6 厘米，周长是多少厘米？只回答数字。", "30"),
        ("y1-006", "某数的 5 倍减去 17 等于 38，这个数是多少？只回答数字。", "11"),
        (
            "y1-007",
            "甲每分钟走 60 米，乙每分钟走 75 米，两人从同一地点同向出发，10 分钟后相距多少米？只回答数字。",
            "150",
        ),
        ("y1-008", "一个数除以 4 再加 7 等于 15，这个数是多少？只回答数字。", "32"),
        ("y1-009", "4 个连续整数之和是 38，其中最小的数是多少？只回答数字。", "8"),
        (
            "y1-010",
            "一桶水连桶重 25 千克，倒出一半水后连桶重 14 千克，桶重多少千克？只回答数字。",
            "3",
        ),
        (
            "y1-011",
            "一本书共 240 页，小明第一天看了 1/4，第二天看了剩下的 1/3，还剩多少页？只回答数字。",
            "120",
        ),
        ("y1-012", "计算 2^3 × 3^2 - 5 × 4。只回答数字。", "52"),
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

    lookup = [
        (
            "y2-001",
            "读取 tasks/workspace/y2-001/items.csv，计算 price×qty 的总和，只回答数字，保留两位小数。",
            "81.00",
        ),
        (
            "y2-002",
            "读取 tasks/workspace/y2-002/data.txt，求所有数值之和，只回答数字。",
            "21",
        ),
        (
            "y2-003",
            "读取 tasks/workspace/y2-003/records.jsonl，求 active 为 true 的记录数量，只回答数字。",
            "4",
        ),
        (
            "y2-004",
            "读取 tasks/workspace/y2-004/scores.csv，求 class=A 的 score 最大值，只回答数字。",
            "95",
        ),
        (
            "y2-005",
            "读取 tasks/workspace/y2-005/sales.csv，求 region=west 且 month=2 的 amount 总和，只回答数字。",
            "400",
        ),
        (
            "y2-006",
            "读取 tasks/workspace/y2-006/prices.txt，求价格大于 10 的商品数量，只回答数字。",
            "3",
        ),
        (
            "y2-007",
            "读取 tasks/workspace/y2-007/data 下的 a.csv 和 b.csv，分别求 value 列总和，再回答两者之和，只回答数字。",
            "21",
        ),
        (
            "y2-008",
            "读取 tasks/workspace/y2-008/README.txt，按其中 data_files 指定的文件读取，求 value 列最小值，只回答数字。",
            "5",
        ),
        (
            "y2-009",
            "读取 tasks/workspace/y2-009/orders.csv，求 product=book 的总数量，只回答数字。",
            "10",
        ),
        (
            "y2-010",
            "读取 tasks/workspace/y2-010/temps.csv，求最高温度与最低温度之差，只回答数字。",
            "13",
        ),
        (
            "y2-011",
            "读取 tasks/workspace/y2-011/stats.csv，求 group=x 的 value 平均值，只回答数字，保留两位小数。",
            "25.00",
        ),
        (
            "y2-012",
            "读取 tasks/workspace/y2-012/notes.txt，求 A 与 B 数值的乘积，只回答数字。",
            "96",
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
        WORKSPACE / "y2-001" / "items.csv",
        "name,price,qty\npen,4.25,2\nbook,7.50,3\nbag,10.00,5\n",
    )
    write_text(WORKSPACE / "y2-002" / "data.txt", "apple=5\nbanana=7\ncherry=9\n")
    records = [
        {"user": "a", "score": 10, "active": True},
        {"user": "b", "score": 20, "active": False},
        {"user": "c", "score": 30, "active": True},
        {"user": "d", "score": 40, "active": True},
        {"user": "e", "score": 50, "active": True},
        {"user": "f", "score": 60, "active": False},
    ]
    write_text(
        WORKSPACE / "y2-003" / "records.jsonl",
        "\n".join(json.dumps(r) for r in records) + "\n",
    )
    write_text(
        WORKSPACE / "y2-004" / "scores.csv",
        "student,class,score\na,A,88\nb,A,95\nc,A,76\nd,B,99\n",
    )
    write_text(
        WORKSPACE / "y2-005" / "sales.csv",
        "region,month,amount\nwest,2,140\nwest,2,260\nwest,3,500\neast,2,700\n",
    )
    write_text(
        WORKSPACE / "y2-006" / "prices.txt",
        "5.5\n12\n9.9\n15\n20\n",
    )
    write_text(WORKSPACE / "y2-007" / "data" / "a.csv", "value\n1\n2\n3\n")
    write_text(WORKSPACE / "y2-007" / "data" / "b.csv", "value\n4\n5\n6\n")
    write_text(WORKSPACE / "y2-008" / "README.txt", "data_files: actual.csv\nignore: fake.csv\n")
    write_text(
        WORKSPACE / "y2-008" / "actual.csv",
        "name,value\na,12\nb,7\nc,19\nd,5\n",
    )
    write_text(WORKSPACE / "y2-008" / "fake.csv", "name,value\nx,0\ny,99\n")
    write_text(
        WORKSPACE / "y2-009" / "orders.csv",
        "order_id,product,qty\n1,book,3\n2,pen,4\n3,book,5\n4,book,2\n",
    )
    write_text(
        WORKSPACE / "y2-010" / "temps.csv",
        "day,temp\n1,12\n2,18\n3,15\n4,25\n5,20\n",
    )
    write_text(
        WORKSPACE / "y2-011" / "stats.csv",
        "group,value\nx,10\nx,20\nx,30\nx,40\ny,100\n",
    )
    write_text(
        WORKSPACE / "y2-012" / "notes.txt",
        "A: 12 B: 8\n",
    )

    code = [
        (
            "y3-001",
            "修复 tasks/workspace/y3-001 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "list_utils.py",
            "def second_largest(nums):\n    return max(nums)\n",
            "from list_utils import second_largest\n\n\ndef test_second_largest():\n"
            "    assert second_largest([4, 1, 7, 7]) == 4\n"
            "    assert second_largest([2, 5]) == 2\n",
        ),
        (
            "y3-002",
            "修复 tasks/workspace/y3-002 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "string_utils.py",
            "def count_vowels(s):\n    return len(s)\n",
            "from string_utils import count_vowels\n\n\ndef test_count_vowels():\n"
            "    assert count_vowels(\"hello\") == 2\n"
            "    assert count_vowels(\"AEIOU\") == 5\n"
            "    assert count_vowels(\"bcdf\") == 0\n",
        ),
        (
            "y3-003",
            "修复 tasks/workspace/y3-003 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "math_utils.py",
            "def sum_even(nums):\n    return sum(n for n in nums if n % 2 == 1)\n",
            "from math_utils import sum_even\n\n\ndef test_sum_even():\n"
            "    assert sum_even([1, 2, 3, 4]) == 6\n"
            "    assert sum_even([]) == 0\n"
            "    assert sum_even([1, 3]) == 0\n",
        ),
        (
            "y3-004",
            "修复 tasks/workspace/y3-004 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "dict_utils.py",
            "def invert_dict(d):\n    return {v: k for k, v in d.items()}\n",
            "from dict_utils import invert_dict\n\n\ndef test_invert_dict():\n"
            "    assert invert_dict({\"a\": 1, \"b\": 1, \"c\": 2}) == {1: [\"a\", \"b\"], 2: [\"c\"]}\n",
        ),
        (
            "y3-005",
            "修复 tasks/workspace/y3-005 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "date_utils.py",
            "def is_leap(y):\n    return y % 4 == 0\n",
            "from date_utils import is_leap\n\n\ndef test_is_leap():\n"
            "    assert is_leap(1900) is False\n"
            "    assert is_leap(2000) is True\n"
            "    assert is_leap(2024) is True\n",
        ),
        (
            "y3-006",
            "修复 tasks/workspace/y3-006 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "sort_utils.py",
            "def top_k(nums, k):\n    return sorted(nums)[:k]\n",
            "from sort_utils import top_k\n\n\ndef test_top_k():\n"
            "    assert top_k([1, 3, 2, 5], 2) == [5, 3]\n"
            "    assert top_k([4], 1) == [4]\n",
        ),
        (
            "y3-007",
            "修复 tasks/workspace/y3-007 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "matrix_utils.py",
            "def diag_sum(m):\n    return sum(x for row in m for x in row)\n",
            "from matrix_utils import diag_sum\n\n\ndef test_diag_sum():\n"
            "    assert diag_sum([[1, 2], [3, 4]]) == 5\n"
            "    assert diag_sum([[1, 2, 3], [4, 5, 6], [7, 8, 9]]) == 15\n",
        ),
        (
            "y3-008",
            "修复 tasks/workspace/y3-008 中的代码 bug，使 pytest 全部通过。完成后只回答 DONE。",
            "chunk_utils.py",
            "def chunk_list(items, size):\n    return [items[i:i + size - 1] for i in range(0, len(items), size - 1)]\n",
            "from chunk_utils import chunk_list\n\n\ndef test_chunk_list():\n"
            "    assert chunk_list([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]\n"
            "    assert chunk_list([], 3) == []\n"
            "    assert chunk_list([1], 3) == [[1]]\n",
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

    extra_path = TASKS_DIR / "extra2_tasks.jsonl"
    extra_path.write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n",
        encoding="utf-8",
    )

    combined: list[dict] = []
    for name in ("tasks.jsonl", "hard_tasks.jsonl", "extra_tasks.jsonl", "extra2_tasks.jsonl"):
        path = TASKS_DIR / name
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                combined.append(json.loads(line))
    expanded = TASKS_DIR / "all_tasks_v3.jsonl"
    expanded.write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in combined) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {extra_path} ({len(tasks)} tasks)")
    print(f"wrote {expanded} ({len(combined)} tasks)")


if __name__ == "__main__":
    main()
