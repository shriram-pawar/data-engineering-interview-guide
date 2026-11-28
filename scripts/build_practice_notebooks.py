"""Build the practice notebooks in 07-practice-environments/notebooks/ from
03-code/python/ and 03-code/pyspark/ (problem text and answers).

Usage (needs `pip install nbformat`):
    python scripts/build_practice_notebooks.py
    python scripts/build_practice_notebooks.py --with-solutions <out_dir>
--with-solutions writes test copies where each stub is replaced by the
solution from coding-solutions.md (used only to test the check cells).
"""
import re
import sys
from pathlib import Path

import nbformat as nbf

REPO = Path(__file__).resolve().parent.parent
WITH_SOL = "--with-solutions" in sys.argv
OUT = Path(sys.argv[sys.argv.index("--with-solutions") + 1]) if WITH_SOL else REPO / "07-practice-environments" / "notebooks"
BASE = "https://github.com/shriram-pawar/data-engineering-interview-guide/blob/main"


def sections(md_path, prefix):
    """Return {id: (heading, body)} for '### <id>. ...' sections."""
    text = (REPO / md_path).read_text()
    out = {}
    for block in re.split(r"\n---\n", text):
        m = re.search(rf"^### ({prefix}\d+)\.(.*)$", block, re.M)
        if m:
            out[m.group(1)] = (m.group(0)[4:].strip(), block[m.end():].strip())
    return out


def first_code(body):
    m = re.search(r"```python\n(.*?)```", body, re.S)
    return m.group(1).rstrip() if m else ""


# --------------------------------------------------------------------------- Python
PY_STUBS = {
    "P1": "def dedupe_latest(records, key, ts_field):\n    raise NotImplementedError",
    "P2": "def merge_intervals(intervals):\n    raise NotImplementedError",
    "P3": "from datetime import date, timedelta\n\ndef longest_streak(dates):\n    raise NotImplementedError",
    "P4": "def chunk(iterable, size):\n    raise NotImplementedError",
    "P5": "def top_k_frequent(items, k):\n    raise NotImplementedError",
    "P6": "def flatten_dict(d, parent_key=\"\", sep=\".\"):\n    raise NotImplementedError",
    "P7": "import time, functools\n\ndef retry(max_attempts=3, base_delay=0.01):\n    raise NotImplementedError",
    "P8": "def has_cycle(graph):\n    raise NotImplementedError",
    "P9": "import re\n\ndef parse_log_line(line):\n    raise NotImplementedError",
    "P10": "class LRUCache:\n    def __init__(self, capacity):\n        raise NotImplementedError\n\n    def get(self, key):\n        raise NotImplementedError\n\n    def put(self, key, value):\n        raise NotImplementedError",
    "P11": "class MovingAverage:\n    def __init__(self, window_size):\n        raise NotImplementedError\n\n    def next(self, value):\n        raise NotImplementedError",
    "P12": "def find_gaps(ids):\n    raise NotImplementedError",
}
PY_CHECKS = {
    "P1": """records = [
    {"id": 1, "val": "a", "ts": 10},
    {"id": 2, "val": "b", "ts": 12},
    {"id": 1, "val": "a-updated", "ts": 15},
]
result = sorted(dedupe_latest(records, key="id", ts_field="ts"), key=lambda r: r["id"])
assert result == [{"id": 1, "val": "a-updated", "ts": 15}, {"id": 2, "val": "b", "ts": 12}], result""",
    "P2": "assert merge_intervals([(1, 3), (2, 6), (8, 10), (15, 18)]) == [(1, 6), (8, 10), (15, 18)]\nassert merge_intervals([]) == []",
    "P3": """from datetime import date, timedelta
d = date(2026, 3, 1)
log = [d, d + timedelta(1), d + timedelta(1), d + timedelta(2), d + timedelta(5), d + timedelta(6)]
assert longest_streak(log) == 3
assert longest_streak(list(reversed(log))) == 3
assert longest_streak([]) == 0""",
    "P4": "assert list(chunk(range(10), 3)) == [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9]]\nassert list(chunk([], 3)) == []",
    "P5": "assert set(top_k_frequent([\"a\", \"b\", \"a\", \"c\", \"b\", \"a\"], 2)) == {\"a\", \"b\"}",
    "P6": """nested = {"user": {"id": 1, "address": {"city": "NYC", "zip": "10001"}}, "active": True}
assert flatten_dict(nested) == {"user.id": 1, "user.address.city": "NYC", "user.address.zip": "10001", "active": True}""",
    "P7": """calls = {"n": 0}

@retry(max_attempts=3, base_delay=0.01)
def flaky():
    calls["n"] += 1
    if calls["n"] < 3:
        raise ConnectionError("temporary failure")
    return "ok"

assert flaky() == "ok" and calls["n"] == 3

@retry(max_attempts=2, base_delay=0.01)
def always_fails():
    raise ValueError("boom")

try:
    always_fails()
    raise AssertionError("expected ValueError")
except ValueError:
    pass""",
    "P8": """assert has_cycle({"extract": ["transform"], "transform": ["load"], "load": []}) is False
assert has_cycle({"extract": ["transform"], "transform": ["load"], "load": ["extract"]}) is True""",
    "P9": """line = '192.168.1.1 - - [10/Jan/2024:13:55:36] "GET /index.html HTTP/1.1" 200'
assert parse_log_line(line) == {"ip": "192.168.1.1", "timestamp": "10/Jan/2024:13:55:36",
                                "method": "GET", "path": "/index.html", "status": 200}
assert parse_log_line("not a log line") is None""",
    "P10": """c = LRUCache(2)
c.put("a", 1); c.put("b", 2)
assert c.get("a") == 1      # "a" is now most recently used
c.put("c", 3)               # evicts "b"
assert c.get("b") == -1 and c.get("c") == 3 and c.get("a") == 1""",
    "P11": """ma = MovingAverage(3)
out = [ma.next(x) for x in [1, 10, 3, 5]]
assert [round(v, 3) for v in out] == [1.0, 5.5, 4.667, 6.0], out""",
    "P12": "assert find_gaps([1, 2, 3, 7, 8, 10]) == [(4, 6), (9, 9)]\nassert find_gaps([1, 2, 3]) == []",
}


def python_notebook():
    probs = sections("03-code/python/coding-problems.md", "P")
    sols = sections("03-code/python/coding-solutions.md", "P")
    nb = nbf.v4.new_notebook()
    cells = [nbf.v4.new_markdown_cell(
        "# Python practice: data engineer interview problems\n\n"
        "Runnable version of [`03-code/python/coding-problems.md`]"
        f"({BASE}/03-code/python/coding-problems.md).\n\n"
        "For each problem: write your code in the **solution** cell, then run the **check** cell. "
        "A check prints `✅` when your answer is right; otherwise it raises an `AssertionError` or `NotImplementedError`.\n\n"
        f"Answers: [`coding-solutions.md`]({BASE}/03-code/python/coding-solutions.md). "
        f"Setup guide: [`07-practice-environments/python-colab.md`]({BASE}/07-practice-environments/python-colab.md).\n\n"
        "In Colab, use **File → Save a copy in Drive** first so your work is saved."
    ), nbf.v4.new_code_cell("import sys\nprint(\"Python\", sys.version.split()[0], \"is ready\")")]
    for pid in PY_STUBS:
        heading, body = probs[pid]
        cells.append(nbf.v4.new_markdown_cell(f"## {heading}\n\n{body}"))
        code = first_code(sols[pid][1]) if WITH_SOL else "# Your solution\n" + PY_STUBS[pid]
        cells.append(nbf.v4.new_code_cell(code))
        cells.append(nbf.v4.new_code_cell(f"# Check {pid}\n{PY_CHECKS[pid]}\nprint(\"✅ {pid} passed\")"))
    nb.cells = cells
    return nb


# --------------------------------------------------------------------------- PySpark
SPARK_SETUP = '''# Setup: works in Google Colab and in Databricks Free Edition.
# Databricks already gives you a `spark` session; Colab needs PySpark installed first.
import importlib.util, subprocess, sys

try:
    spark  # noqa: F821  (defined by Databricks)
    print("Using the existing Spark session")
except NameError:
    if importlib.util.find_spec("pyspark") is None:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pyspark"])
    from pyspark.sql import SparkSession
    spark = SparkSession.builder.master("local[2]").appName("practice").getOrCreate()

from pyspark.sql import functions as F
from pyspark.sql.window import Window

spark.range(3).show()   # hello world: prints ids 0, 1, 2
print("Spark", spark.version, "is ready")'''

# Sample data for each problem (from coding-problems.md, plus data for PS6, which has none there)
SPARK_DATA = {
    "PS1": 'lines = spark.createDataFrame([("the quick brown fox",), ("the fox jumps",)], ["line"])',
    "PS2": '''orders = spark.createDataFrame([
    (1, "2024-01-01", 100), (1, "2024-01-02", 50), (1, "2024-01-03", 25),
    (2, "2024-01-01", 200),
], ["customer_id", "order_date", "amount"])''',
    "PS3": '''records = spark.createDataFrame([
    (1, "a", 10), (1, "a-updated", 15), (2, "b", 12),
], ["id", "val", "ts"])''',
    "PS4": '''events = spark.createDataFrame([
    (1, "2024-01-01 10:00:00", "login"), (1, "2024-01-01 12:00:00", "logout"),
    (2, "2024-01-01 09:00:00", "login"),
], ["user_id", "event_ts", "event_type"])''',
    "PS5": '''raw = spark.createDataFrame([
    (1, "a@x.com", 100), (2, None, 200), (3, "c@x.com", None),
], ["id", "email", "amount"])''',
    "PS6": '''orders_nested = spark.createDataFrame(
    [(1, [("SKU-A", 2), ("SKU-B", 1)]), (2, [("SKU-C", 5)])],
    "order_id INT, items ARRAY<STRUCT<sku: STRING, qty: INT>>",
)''',
    "PS7": '''sales = spark.createDataFrame([
    ("electronics", "phone", 500), ("electronics", "laptop", 1000),
    ("electronics", "cable", 20), ("clothing", "shirt", 50), ("clothing", "shoes", 80),
], ["category", "product", "sales"])''',
    "PS8": '''clicks = spark.createDataFrame([
    (1, 0), (1, 100), (1, 200), (1, 2000), (1, 2050),
], ["user_id", "ts_seconds"])''',
    "PS9": '''dept_rev = spark.createDataFrame([
    (1, 8000, "Jan"), (2, 9000, "Jan"), (1, 7000, "Feb"),
], ["id", "revenue", "month"])''',
    "PS10": '''big = spark.createDataFrame([(i, i % 5) for i in range(1000)], ["id", "category_id"])
small = spark.createDataFrame([(0, "a"), (1, "b"), (2, "c"), (3, "d"), (4, "e")], ["category_id", "category_name"])''',
}
SPARK_STUBS = {
    "PS1": "counts = None  # DataFrame with columns: word, count",
    "PS2": "result = None  # orders plus a running_total column",
    "PS3": "deduped = None  # one row per id, the one with the max ts",
    "PS4": "agg = None  # columns: user_id, first_event, last_event",
    "PS5": "good = None  # rows with email AND amount present\nbad = None   # everything else",
    "PS6": "flat = None  # columns: order_id, sku, qty (one row per line item)",
    "PS7": "top1 = None  # top product per category",
    "PS8": "sessioned = None  # clicks plus a session_id column",
    "PS9": "pivoted = None  # columns: id, Jan, Feb",
    "PS10": "joined = None  # big joined to small without shuffling big",
}
SPARK_CHECKS = {
    "PS1": 'got = {r["word"]: r["count"] for r in counts.collect()}\nassert got == {"the": 2, "fox": 2, "quick": 1, "brown": 1, "jumps": 1}, got',
    "PS2": 'got = [r["running_total"] for r in result.filter("customer_id = 1").orderBy("order_date").collect()]\nassert got == [100, 150, 175], got',
    "PS3": 'got = sorted((r["id"], r["val"]) for r in deduped.collect())\nassert got == [(1, "a-updated"), (2, "b")], got',
    "PS4": 'got = {r["user_id"]: (str(r["first_event"]), str(r["last_event"])) for r in agg.collect()}\nassert got == {1: ("2024-01-01 10:00:00", "2024-01-01 12:00:00"), 2: ("2024-01-01 09:00:00", "2024-01-01 09:00:00")}, got',
    "PS5": 'assert sorted(r["id"] for r in good.collect()) == [1]\nassert sorted(r["id"] for r in bad.collect()) == [2, 3]',
    "PS6": 'got = sorted((r["order_id"], r["sku"], r["qty"]) for r in flat.collect())\nassert got == [(1, "SKU-A", 2), (1, "SKU-B", 1), (2, "SKU-C", 5)], got',
    "PS7": 'got = {r["category"]: r["product"] for r in top1.collect()}\nassert got == {"electronics": "laptop", "clothing": "shoes"}, got',
    "PS8": 'got = [r["session_id"] for r in sessioned.orderBy("ts_seconds").collect()]\nassert got == [1, 1, 1, 2, 2], got',
    "PS9": 'got = {r["id"]: (r["Jan"], r["Feb"]) for r in pivoted.collect()}\nassert got == {1: (8000, 7000), 2: (9000, None)}, got',
    "PS10": 'assert joined.count() == 1000\nassert set(joined.columns) == {"id", "category_id", "category_name"}',
}


def solution_code(pid, body):
    code = first_code(body)
    # PS5 writes to a placeholder bucket; skip the writes in the notebook
    code = "\n".join(l for l in code.splitlines() if ".write." not in l)
    return code.strip()


def pyspark_notebook():
    probs = sections("03-code/pyspark/coding-problems.md", "PS")
    sols = sections("03-code/pyspark/coding-solutions.md", "PS")
    nb = nbf.v4.new_notebook()
    cells = [nbf.v4.new_markdown_cell(
        "# PySpark practice: data engineer interview problems\n\n"
        "Runnable version of [`03-code/pyspark/coding-problems.md`]"
        f"({BASE}/03-code/pyspark/coding-problems.md).\n\n"
        "Works in **Google Colab** and **Databricks Free Edition**. "
        f"Setup guide: [`07-practice-environments/pyspark.md`]({BASE}/07-practice-environments/pyspark.md).\n\n"
        "1. Run the setup cell (in Colab the first run installs PySpark and takes about a minute).\n"
        "2. For each problem, run the **data** cell, write your code in the **solution** cell, then run the **check** cell.\n\n"
        f"Answers: [`coding-solutions.md`]({BASE}/03-code/pyspark/coding-solutions.md)."
    ), nbf.v4.new_code_cell(SPARK_SETUP)]
    for pid in SPARK_STUBS:
        heading, body = probs[pid]
        body = re.sub(r"```python\n.*?```", "", body, flags=re.S).strip()
        if pid == "PS6":
            body += "\n\nThe sample data below is new for this notebook (the problem file has none)."
        cells.append(nbf.v4.new_markdown_cell(f"## {heading}\n\n{body}".strip()))
        cells.append(nbf.v4.new_code_cell(f"# Data for {pid}\n{SPARK_DATA[pid]}"))
        code = solution_code(pid, sols[pid][1]) if WITH_SOL else f"# Your solution\n{SPARK_STUBS[pid]}"
        cells.append(nbf.v4.new_code_cell(code))
        cells.append(nbf.v4.new_code_cell(f"# Check {pid}\n{SPARK_CHECKS[pid]}\nprint(\"✅ {pid} passed\")"))
    nb.cells = cells
    return nb


OUT.mkdir(parents=True, exist_ok=True)
for name, nb in [("python-practice.ipynb", python_notebook()), ("pyspark-practice.ipynb", pyspark_notebook())]:
    nb.metadata = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                   "language_info": {"name": "python"}, "colab": {"provenance": []}}
    for i, cell in enumerate(nb.cells):       # stable ids, so rebuilds give identical files
        cell.id = f"cell-{i:03d}"
    nbf.validate(nb)
    nbf.write(nb, OUT / name)
    print("wrote", OUT / name)
