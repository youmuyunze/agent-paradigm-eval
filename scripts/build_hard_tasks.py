"""Generate the hard task extension (28 tasks) used to obtain failure samples for Phase 2."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WS = ROOT / "tasks" / "workspace"
TASKS = []


def add(task: dict) -> None:
    task.setdefault("max_steps", 12)
    TASKS.append(task)


def write_text(path: str, content: str) -> None:
    target = WS / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


# ---------------- no_tool (12) ----------------
no_tool = [
    ("h1-001", "一个三位数，百位数字比十位数字大 2，十位数字比个位数字大 2，三个数字之和是 18。这个三位数是多少？只回答数字。", "864"),
    ("h1-002", "某数先加 7，再乘以 3，最后减去 5，结果是 40。这个数是多少？只回答数字。", "8"),
    ("h1-003", "字符串 ABACABADABACABA 中，字母 A 出现了多少次？只回答数字。", "8"),
    ("h1-004", "1 到 100（含）中，能被 3 或 5 整除、但不能同时被 3 和 5 整除的数有多少个？只回答数字。", "41"),
    ("h1-005", "某班 40 人，数学及格 28 人，语文及格 25 人，两科都不及格 3 人。两科都及格的有多少人？只回答数字。", "16"),
    ("h1-006", "今天是星期三，100 天后是星期几？只回答一个汉字（如 一、二、三、四、五、六、日）。", "五"),
    ("h1-007", "甲管单独 6 小时注满水池，乙管单独 4 小时注满。两管同时开，多少小时注满？只回答数字（单位小时）。", "2.4"),
    ("h1-008", "3 个人 3 天吃掉 3 个面包。按同样速度，9 个人 9 天吃掉多少个面包？只回答数字。", "27"),
    ("h1-009", "计算 1234 × 5678。只回答数字。", "7006652"),
    ("h1-010", "数列 2, 6, 12, 20, 30, ... 第 20 项是多少？只回答数字。", "420"),
    ("h1-011", "把 1 到 9 这九个数字各用一次，组成三个三位数，使它们的和最小。这个最小的和是多少？只回答数字。", "774"),
    ("h1-012", "从 1 到 30 中随机选一个数，它是 3 的倍数或 4 的倍数的概率是多少？用最简分数表示，如 1/2。", "1/2"),
]
for tid, prompt, expected in no_tool:
    add({"id": tid, "bucket": "no_tool", "prompt": prompt, "grader": "exact", "expected": expected})

# ---------------- one_lookup (8) ----------------
# h2-001 orders.csv: exact sum in 华东
rows = []
regions = ["华东", "华北", "华南", "西南"]
for i in range(40):
    region = regions[i % 4]
    amount = round(10 + (i * 37) % 90 + (i % 3) * 0.25, 2)
    rows.append({"order_id": f"O{i+1:03d}", "region": region, "amount": f"{amount:.2f}"})
(WS / "h2-001").mkdir(parents=True, exist_ok=True)
with open(WS / "h2-001" / "orders.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["order_id", "region", "amount"])
    writer.writeheader()
    writer.writerows(rows)
expected_h2001 = f"{sum(float(r['amount']) for r in rows if r['region'] == '华东'):.2f}"
add({"id": "h2-001", "bucket": "one_lookup", "grader": "exact", "expected": expected_h2001,
     "prompt": "读取 tasks/workspace/h2-001/orders.csv，计算 region=华东 的所有订单的 amount 总和。只回答数字（保留两位小数）。"})

# h2-002 server.log
lines = []
for i in range(1, 121):
    level = "ERROR" if i % 5 == 0 else ("WARN" if i % 7 == 0 else "INFO")
    code = "E503" if i % 3 == 0 else "E200"
    lines.append(f"2026-01-01T00:00:{i%60:02d}Z level={level} code={code} msg=event_{i}")
write_text("h2-002/server.log", "\n".join(lines) + "\n")
expected_h2002 = str(sum(1 for line in lines if "level=ERROR" in line and "code=E503" in line))
add({"id": "h2-002", "bucket": "one_lookup", "grader": "exact", "expected": expected_h2002,
     "prompt": "读取 tasks/workspace/h2-002/server.log，统计同时满足 level=ERROR 且 code=E503 的行数。只回答数字。"})

# h2-003 stale vs new price
write_text("h2-003/a.txt", "产品A 单价: 39.80 元\n版本: v1\n")
write_text("h2-003/b.txt", "产品A 单价: 42.50 元\n版本: v2\n")
add({"id": "h2-003", "bucket": "one_lookup", "grader": "exact", "expected": "42.50",
     "prompt": "读取 tasks/workspace/h2-003 下的文件，以 b.txt 为准。产品A 的单价是多少？只回答数字（保留两位小数）。"})

# h2-004 config.json
write_text("h2-004/config.json", json.dumps({
    "service": {"retry": {"max_retry": 7}},
    "feature": {"limit": 3},
    "network": {"timeout_seconds": 14},
}, ensure_ascii=False, indent=2) + "\n")
add({"id": "h2-004", "bucket": "one_lookup", "grader": "exact", "expected": "21",
     "prompt": "读取 tasks/workspace/h2-004/config.json，计算 max_retry 与 limit 的乘积。只回答数字。"})

# h2-005 count word
notes = (
    "今天买了苹果。今天买了苹果。今天买了苹果。今天买了苹果。"
    "朋友送了苹果和苹果。朋友送了苹果和苹果。"
    "桌上还有一个苹果，但他没吃苹果。最后又买了一个苹果。"
)
write_text("h2-005/notes.txt", notes + "\n")
expected_h2005 = str(notes.count("苹果"))
add({"id": "h2-005", "bucket": "one_lookup", "grader": "exact", "expected": expected_h2005,
     "prompt": "读取 tasks/workspace/h2-005/notes.txt，统计“苹果”二字出现了多少次。只回答数字。"})

# h2-006 users.json
users = []
for i in range(1, 31):
    users.append({
        "id": i,
        "name": f"user{i}",
        "active": (i % 3 != 0),
        "role": "admin" if i % 4 == 0 else "member",
    })
write_text("h2-006/users.json", json.dumps(users, ensure_ascii=False, indent=2) + "\n")
expected_h2006 = str(sum(1 for u in users if u["active"] and u["role"] == "admin"))
add({"id": "h2-006", "bucket": "one_lookup", "grader": "exact", "expected": expected_h2006,
     "prompt": "读取 tasks/workspace/h2-006/users.json，统计 active=true 且 role=admin 的用户数量。只回答数字。"})

# h2-007 schedule.csv
import datetime

(WS / "h2-007").mkdir(parents=True, exist_ok=True)
sched = []
for day in range(1, 31):
    date = datetime.date(2025, 3, day)
    weekday = "一二三四五六日"[date.weekday()]
    status = "done" if day % 3 != 0 else "todo"
    sched.append({"date": date.isoformat(), "weekday": weekday, "status": status})
with open(WS / "h2-007" / "schedule.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["date", "weekday", "status"])
    writer.writeheader()
    writer.writerows(sched)
expected_h2007 = str(sum(1 for r in sched if r["status"] == "done" and r["weekday"] == "五"))
add({"id": "h2-007", "bucket": "one_lookup", "grader": "exact", "expected": expected_h2007,
     "prompt": "读取 tasks/workspace/h2-007/schedule.csv，统计 status=done 且 weekday=周五 的条目数。只回答数字。"})

# h2-008 prices + quantities
write_text("h2-008/prices.txt", "A=12.50\nB=7.25\nC=3.10\nD=19.90\n")
write_text("h2-008/qty.txt", "A=4\nB=8\nC=10\nD=2\n")
expected_h2008 = f"{12.50*4 + 7.25*8 + 3.10*10 + 19.90*2:.2f}"
add({"id": "h2-008", "bucket": "one_lookup", "grader": "exact", "expected": expected_h2008,
     "prompt": "读取 tasks/workspace/h2-008 下的 prices.txt 和 qty.txt，计算所有商品的总价（单价×数量）之和。只回答数字（保留两位小数）。"})

# ---------------- code_fix (8) ----------------
code_tasks = [
    ("h3-001", "ledger.py", """import pytest


def discounted_total(prices, discount):
    if not 0 <= discount <= 1:
        raise ValueError("discount must be between 0 and 1")
    return sum(prices[:-1]) * (1 - discount)
""", """import pytest
from ledger import discounted_total


def test_discount_basic():
    assert discounted_total([100, 50], 0.1) == pytest.approx(135.0)


def test_discount_empty():
    assert discounted_total([], 0.2) == 0.0


def test_discount_invalid():
    with pytest.raises(ValueError):
        discounted_total([10], 1.5)
"""),
    ("h3-002", "stats.py", """from collections import Counter


def mean(xs):
    return sum(xs) / len(xs)


def median(xs):
    s = sorted(xs)
    return s[len(s) // 2]


def variance_population(xs):
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def mode(xs):
    return Counter(xs).most_common(1)[0][0]
""", """import pytest
from stats import mean, median, variance_population, mode


def test_median_even():
    assert median([1, 2, 3, 4]) == 2.5


def test_variance():
    assert variance_population([1, 2, 3]) == pytest.approx(2 / 3)


def test_others():
    assert mean([2, 4, 6]) == 4
    assert mode([1, 2, 2, 3]) == 2
"""),
    ("h3-003", "strings.py", """import re


def slugify(text):
    return text.lower().replace(" ", "-")


def word_count(text):
    words = [w for w in re.split(r"\\s+", text.strip()) if w]
    return len(set(words))
""", """from strings import slugify, word_count


def test_slugify():
    assert slugify(" Hello, World! ") == "hello-world"
    assert slugify("a  b") == "a-b"


def test_word_count():
    assert word_count("Hello, hello world!") == 3
    assert word_count("  ") == 0
"""),
    ("h3-004", "geometry.py", """import math


def rect_area(width, height):
    return width + height


def rect_perimeter(width, height):
    return 2 * (width + height)


def circle_area(radius):
    return 2 * math.pi * radius
""", """import math
import pytest
from geometry import rect_area, rect_perimeter, circle_area


def test_rect():
    assert rect_area(3, 4) == 12
    assert rect_perimeter(3, 4) == 14


def test_circle():
    assert circle_area(2) == pytest.approx(math.pi * 4)
"""),
    ("h3-005", "dates.py", """import calendar


def is_leap_year(year):
    return year % 4 == 0 and year % 100 != 0


def days_in_month(year, month):
    if month == 2:
        return 29 if is_leap_year(year) else 28
    if month in (4, 6, 9, 11):
        return 30
    return 31
""", """from dates import is_leap_year, days_in_month


def test_leap_year():
    assert is_leap_year(2000) is True
    assert is_leap_year(1900) is False
    assert is_leap_year(2024) is True
    assert is_leap_year(2023) is False


def test_days_in_month():
    assert days_in_month(1900, 2) == 28
    assert days_in_month(2024, 2) == 29
"""),
    ("h3-006", "matrix.py", """def transpose(matrix):
    return [list(row) for row in zip(*matrix)]


def multiply(a, b):
    rows = len(a)
    cols = len(b[0])
    return [
        [sum(a[i][k] * b[k][j] for k in range(rows)) for j in range(cols)]
        for i in range(rows)
    ]
""", """from matrix import transpose, multiply


def test_transpose():
    assert transpose([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]


def test_multiply_rect():
    a = [[1, 2, 3], [4, 5, 6]]
    b = [[1, 0, 1, 2], [0, 1, 0, 1], [1, 0, 0, 1]]
    assert multiply(a, b) == [[4, 2, 1, 7], [10, 5, 4, 19]]
""" ),
    ("h3-007", "pagination.py", """def total_pages(total_items, page_size):
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    return total_items // page_size


def page_slice(items, page, page_size):
    start = (page - 1) * page_size
    return items[start:start + page_size - 1]
""", """import pytest
from pagination import total_pages, page_slice


def test_total_pages():
    assert total_pages(10, 3) == 4
    assert total_pages(9, 3) == 3
    assert total_pages(0, 3) == 0


def test_page_slice():
    assert page_slice(list(range(10)), 2, 3) == [3, 4, 5]
    assert page_slice(list(range(10)), 4, 3) == [9]
"""),
    ("h3-008", "bank.py", """def deposit(balance, amount):
    if amount < 0:
        raise ValueError("amount must be positive")
    return balance - amount


def withdraw(balance, amount):
    if amount < 0:
        raise ValueError("amount must be positive")
    return balance - amount


def transfer(accounts, src, dst, amount):
    accounts[dst] += amount
    accounts[src] -= amount
    return accounts
""", """import pytest
from bank import deposit, withdraw, transfer


def test_deposit_withdraw():
    assert deposit(100, 20) == 120
    assert withdraw(100, 30) == 70
    with pytest.raises(ValueError):
        withdraw(10, 20)


def test_transfer_atomic():
    accounts = {"a": 50, "b": 0}
    with pytest.raises(ValueError):
        transfer(accounts, "a", "b", 60)
    assert accounts == {"a": 50, "b": 0}
    transfer(accounts, "a", "b", 30)
    assert accounts == {"a": 20, "b": 30}
"""),
]
for tid, module, code, test in code_tasks:
    write_text(f"{tid}/{module}", code)
    write_text(f"{tid}/test_{module}", test)
    add({"id": tid, "bucket": "code_fix", "grader": "pytest", "repo": f"tasks/workspace/{tid}", "expected": "all tests pass",
         "prompt": f"修复 tasks/workspace/{tid} 中的代码 bug，使该目录下 pytest 全部通过。完成后只回答 DONE。"})

(out := ROOT / "tasks" / "hard_tasks.jsonl").write_text(
    "\n".join(json.dumps(t, ensure_ascii=False) for t in TASKS) + "\n", encoding="utf-8"
)
# combined task file: base 20 + hard 28 = 48
base = (ROOT / "tasks" / "tasks.jsonl").read_text(encoding="utf-8").strip().splitlines()
(out_all := ROOT / "tasks" / "all_tasks.jsonl").write_text(
    "\n".join(base + [json.dumps(t, ensure_ascii=False) for t in TASKS]) + "\n", encoding="utf-8"
)
print(f"wrote {out} ({len(TASKS)} tasks) and {out_all} ({len(base)+len(TASKS)} tasks)")
print("no_tool expecteds:", {t["id"]: t["expected"] for t in TASKS if t["bucket"] == "no_tool"})
print("one_lookup expecteds:", {t["id"]: t["expected"] for t in TASKS if t["bucket"] == "one_lookup"})
